"""
ConduVet — FastAPI application entry point.
"""

import logging
import os
from datetime import datetime, timezone
from typing import Dict

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

load_dotenv()

logger = logging.getLogger("conduvet")

from database import Base, SessionLocal, engine
from models import db_models  # noqa: F401 — ensure models are imported before create_all
from rate_limiter import limiter
from routers.admin import router as admin_router
from routers.auth import router as auth_router
from routers.data import router as data_router
from services.backup_service import setup_backup_scheduler

# ---------------------------------------------------------------------------
# In-memory PIN storage for email authentication
# Structure: {userid: {pin: str, expires_at: datetime, email: str}}
# ---------------------------------------------------------------------------
_pin_store: Dict[str, dict] = {}


def _cleanup_expired_pins():
    """Remove expired PIN records from memory."""
    now = datetime.now(timezone.utc)
    expired_users = [
        userid for userid, data in _pin_store.items()
        if data["expires_at"] <= now
    ]
    for userid in expired_users:
        del _pin_store[userid]


def send_email(to_email: str, subject: str, text_body: str) -> None:
    """
    Send an email using SMTP configuration from the database.

    Args:
        to_email: Recipient email address
        subject: Email subject
        text_body: Email body (plain text)

    Raises:
        Exception if SMTP is not configured or email sending fails
    """
    import smtplib
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart

    # Get SMTP config from database
    db = SessionLocal()
    try:
        from models.db_models import AppConfig
        config = db.query(AppConfig).first()
        if not config or not config.smtp_config:
            raise Exception("SMTP not configured")

        smtp_config = config.smtp_config

        # Extract SMTP settings
        host = smtp_config.get("host")
        port = smtp_config.get("port", 587)
        username = smtp_config.get("username")
        password = smtp_config.get("password", "")
        use_tls = smtp_config.get("use_tls", True)

        # Create email message
        msg = MIMEMultipart()
        msg["From"] = username
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(text_body, "plain"))

        # Send email via SMTP
        with smtplib.SMTP(host, port) as server:
            if use_tls:
                server.starttls()
            if password:  # Only authenticate if password is provided
                server.login(username, password)
            server.send_message(msg)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Create all tables
# ---------------------------------------------------------------------------
Base.metadata.create_all(bind=engine)

# ---------------------------------------------------------------------------
# Incremental schema migrations
# Each migration is idempotent (checks before altering).
# ---------------------------------------------------------------------------
def _run_migrations():
    """Apply any schema changes that create_all does not handle (column additions)."""
    with engine.connect() as conn:
        from sqlalchemy import text

        # Migration 001: add 'vetter' column to data_records if it does not exist.
        result = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'data_records' AND column_name = 'vetter'"
            )
        )
        if result.fetchone() is None:
            conn.execute(
                text("ALTER TABLE data_records ADD COLUMN vetter VARCHAR(255) DEFAULT NULL")
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_data_records_vetter "
                    "ON data_records (vetter)"
                )
            )
            conn.commit()

        # Migration 002: add record locking columns
        result = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'data_records' AND column_name = 'is_locked'"
            )
        )
        if result.fetchone() is None:
            conn.execute(
                text("ALTER TABLE data_records ADD COLUMN is_locked BOOLEAN NOT NULL DEFAULT FALSE")
            )
            conn.execute(
                text("ALTER TABLE data_records ADD COLUMN locked_by VARCHAR(255) DEFAULT NULL")
            )
            conn.execute(
                text("ALTER TABLE data_records ADD COLUMN locked_at TIMESTAMP DEFAULT NULL")
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_data_records_is_locked "
                    "ON data_records (is_locked)"
                )
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_data_records_locked_by "
                    "ON data_records (locked_by)"
                )
            )
            conn.commit()

        # Migration 003: add auto_logout_minutes to AppConfig
        result = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'app_config' AND column_name = 'auto_logout_minutes'"
            )
        )
        if result.fetchone() is None:
            conn.execute(
                text("ALTER TABLE app_config ADD COLUMN auto_logout_minutes INTEGER NOT NULL DEFAULT 30")
            )
            conn.commit()

        # Migration 004: update field_history foreign key to include ON DELETE CASCADE
        result = conn.execute(
            text(
                "SELECT constraint_name FROM information_schema.table_constraints "
                "WHERE table_name = 'field_history' AND constraint_type = 'FOREIGN KEY'"
            )
        )
        fk_info = result.fetchone()
        if fk_info:
            fk_name = fk_info[0]
            # Validate constraint name — must be a safe identifier before embedding in DDL
            import re as _re
            if not _re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', fk_name):
                raise RuntimeError(f"Unexpected constraint name format: {fk_name!r}")
            # Check if the constraint already has CASCADE delete (parameterised — no interpolation)
            cascade_check = conn.execute(
                text(
                    "SELECT delete_rule FROM information_schema.referential_constraints "
                    "WHERE constraint_name = :fk_name"
                ).bindparams(fk_name=fk_name)
            )
            cascade_rule = cascade_check.fetchone()
            if cascade_rule and cascade_rule[0] != 'CASCADE':
                # Drop and recreate the foreign key with CASCADE.
                # fk_name is validated as a safe identifier above.
                conn.execute(
                    text(f"ALTER TABLE field_history DROP CONSTRAINT {fk_name}")
                )
                conn.execute(
                    text(
                        "ALTER TABLE field_history ADD CONSTRAINT field_history_record_id_fkey "
                        "FOREIGN KEY (record_id) REFERENCES data_records(id) ON DELETE CASCADE"
                    )
                )
                conn.commit()

        # Migration 005: make field_history.record_id nullable and change FK to SET NULL.
        # This preserves history rows when a record is deleted (record_id becomes NULL).
        nullable_check = conn.execute(
            text(
                "SELECT is_nullable FROM information_schema.columns "
                "WHERE table_name = 'field_history' AND column_name = 'record_id'"
            )
        )
        nullable_row = nullable_check.fetchone()
        if nullable_row and nullable_row[0] == 'NO':
            # Drop existing FK (may be CASCADE from migration 004)
            fk_result = conn.execute(
                text(
                    "SELECT constraint_name FROM information_schema.table_constraints "
                    "WHERE table_name = 'field_history' AND constraint_type = 'FOREIGN KEY'"
                )
            )
            fk_row = fk_result.fetchone()
            if fk_row:
                import re as _re
                fk_name = fk_row[0]
                if not _re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', fk_name):
                    raise RuntimeError(f"Unexpected FK name format: {fk_name!r}")
                conn.execute(text(f"ALTER TABLE field_history DROP CONSTRAINT {fk_name}"))
            # Make the column nullable
            conn.execute(
                text("ALTER TABLE field_history ALTER COLUMN record_id DROP NOT NULL")
            )
            # Re-add FK with SET NULL
            conn.execute(
                text(
                    "ALTER TABLE field_history ADD CONSTRAINT field_history_record_id_fkey "
                    "FOREIGN KEY (record_id) REFERENCES data_records(id) ON DELETE SET NULL"
                )
            )
            conn.commit()

        # Migration 006: add smtp_config column to app_config
        result = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'app_config' AND column_name = 'smtp_config'"
            )
        )
        if result.fetchone() is None:
            conn.execute(
                text("ALTER TABLE app_config ADD COLUMN smtp_config JSONB DEFAULT '{}'::jsonb")
            )
            conn.commit()

        # Migration 007: add pin_expiration_minutes to app_config
        result = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'app_config' AND column_name = 'pin_expiration_minutes'"
            )
        )
        if result.fetchone() is None:
            conn.execute(
                text("ALTER TABLE app_config ADD COLUMN pin_expiration_minutes INTEGER NOT NULL DEFAULT 15")
            )
            conn.commit()

        # Migration 013: add email and group_name columns to app_users
        result = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'app_users' AND column_name = 'email'"
            )
        )
        if result.fetchone() is None:
            conn.execute(
                text("ALTER TABLE app_users ADD COLUMN email VARCHAR(255) NOT NULL DEFAULT ''")
            )
            conn.execute(
                text("ALTER TABLE app_users ADD COLUMN group_name VARCHAR(255) NOT NULL DEFAULT 'ALL'")
            )
            conn.execute(
                text("ALTER TABLE app_users ADD COLUMN role VARCHAR(50) NOT NULL DEFAULT 'Normal'")
            )
            conn.commit()

        # Migration 014: add group_name column to data_records
        result = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'data_records' AND column_name = 'group_name'"
            )
        )
        if result.fetchone() is None:
            conn.execute(
                text("ALTER TABLE data_records ADD COLUMN group_name VARCHAR(255) NOT NULL DEFAULT 'ALL'")
            )
            conn.execute(
                text("CREATE INDEX IF NOT EXISTS ix_data_records_group_name ON data_records (group_name)")
            )
            conn.commit()

        # Migration 008: add is_protected column to schema_definitions
        result = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'schema_definitions' AND column_name = 'is_protected'"
            )
        )
        if result.fetchone() is None:
            conn.execute(
                text("ALTER TABLE schema_definitions ADD COLUMN IF NOT EXISTS is_protected BOOLEAN NOT NULL DEFAULT FALSE")
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_schema_definitions_is_protected "
                    "ON schema_definitions (is_protected)"
                )
            )
            conn.commit()

        # Migration 009: expand schema_definitions.description from VARCHAR(512) to TEXT
        result = conn.execute(
            text(
                "SELECT data_type FROM information_schema.columns "
                "WHERE table_name = 'schema_definitions' AND column_name = 'description'"
            )
        )
        col_info = result.fetchone()
        if col_info and col_info[0].startswith('character varying'):
            conn.execute(
                text("ALTER TABLE schema_definitions ALTER COLUMN description TYPE TEXT")
            )
            conn.commit()

        # Migration 010: expand schema_definitions.data_type from VARCHAR(512) to TEXT
        # (some data types like long List() with many options exceed 512 chars)
        try:
            conn.execute(
                text("ALTER TABLE schema_definitions ALTER COLUMN data_type TYPE TEXT")
            )
            conn.commit()
        except Exception as e:
            # Column may already be TEXT or error is benign
            logger.warning("Migration 010: could not expand data_type column (may already be TEXT): %s", e)
            conn.rollback()

        # Migration 011: create user_sessions table for login/logout tracking
        try:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS user_sessions (
                    id SERIAL PRIMARY KEY,
                    userid VARCHAR(255) NOT NULL,
                    login_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    logout_at TIMESTAMP WITH TIME ZONE NULL,
                    last_activity TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """))
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_user_sessions_userid ON user_sessions(userid)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_user_sessions_logout_at ON user_sessions(logout_at)"))
            conn.commit()
        except Exception as e:
            # Table may already exist
            logger.warning("Migration 011: could not create user_sessions table (may already exist): %s", e)
            conn.rollback()

        # Migration 012: index last_activity for session-expiration queries
        try:
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_user_sessions_last_activity ON user_sessions(last_activity)"))
            conn.commit()
        except Exception as e:
            logger.warning("Migration 012: could not create index on user_sessions.last_activity: %s", e)
            conn.rollback()

        # Migration 015: add admin_allowed_ips to app_config
        result = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'app_config' AND column_name = 'admin_allowed_ips'"
            )
        )
        if result.fetchone() is None:
            conn.execute(
                text("ALTER TABLE app_config ADD COLUMN admin_allowed_ips JSONB NOT NULL DEFAULT '[\"*.*.*.*\"]'::jsonb")
            )
            conn.commit()

        # Migration 016: add auth_mode to app_config (instance-wide user auth method).
        # Existing installs default to 'otp' to match the previous primary login flow.
        result = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'app_config' AND column_name = 'auth_mode'"
            )
        )
        if result.fetchone() is None:
            conn.execute(
                text("ALTER TABLE app_config ADD COLUMN auth_mode VARCHAR(16) NOT NULL DEFAULT 'otp'")
            )
            conn.commit()


        # Migration 017: preserve existing dataset policies on subsequent starts.
        from services.dataset_access import migrate_access
        migrate_access(conn)
        conn.commit()


_run_migrations()

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="ConduVet",
    description="Crowd-sourced tabular data vetting platform",
    version="0.5.0",
)

# Attach rate limiter and its 429 error handler
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ---------------------------------------------------------------------------
# Security startup checks
# ---------------------------------------------------------------------------
_WEAK_SECRETS = {"conduvet-secret-key-change-in-production", "change-this-in-production", "secret"}
_secret = os.getenv("SECRET_KEY", "")
if not _secret or _secret in _WEAK_SECRETS:
    logger.warning(
        "⚠️  SECRET_KEY is not set or is using a known default value. "
        "Set a strong random SECRET_KEY in your environment before deploying to production. "
        "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
    )

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "")
if not CORS_ORIGINS:
    logger.warning(
        "⚠️  CORS_ORIGINS is not set. Defaulting to http://localhost:3000. "
        "Set CORS_ORIGINS in your environment to the frontend origin(s) for your deployment."
    )
    CORS_ORIGINS = "http://localhost:3000"
origins = [o.strip() for o in CORS_ORIGINS.split(",") if o.strip()] if CORS_ORIGINS != "*" else ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# "Not configured" middleware
# ---------------------------------------------------------------------------

# Routes that are always accessible even when the app is not yet configured
_ALWAYS_ALLOWED = {
    "/api/admin/status",
    "/api/admin/setup",
    "/api/admin/login",
    "/docs",
    "/openapi.json",
    "/redoc",
}


@app.middleware("http")
async def require_configured(request: Request, call_next):
    """
    If AppConfig has no row, block all requests except setup-related routes
    with 503 {"detail": "not_configured"}.
    """
    path = request.url.path
    # Always allow setup/login routes and docs
    if any(path == allowed or path.startswith(allowed) for allowed in _ALWAYS_ALLOWED):
        return await call_next(request)

    db = SessionLocal()
    try:
        from models.db_models import AppConfig
        configured = db.query(AppConfig).first() is not None
    finally:
        db.close()

    if not configured:
        return JSONResponse(
            status_code=503,
            content={"detail": "not_configured"},
        )

    return await call_next(request)


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(admin_router)
app.include_router(auth_router)
app.include_router(data_router)

# ---------------------------------------------------------------------------
# Backup scheduler
# ---------------------------------------------------------------------------
setup_backup_scheduler(app)

# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
