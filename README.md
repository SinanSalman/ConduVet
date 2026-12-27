# ConduVet v0.5

## Dataset access in 0.5

On the admin Files tab, choose **Manage access** on a file card. New uploads and existing datasets initially allow **ALL** groups. Choose **Selected groups only**, search the registered groups, select at least one and save. **ALL** clears individual selections. A user with group value ALL has no special privileges. Unavailable names remain saved until removed. Reusing a group name restores membership.

Click **Active** to suspend all user access immediately. Admins can still edit, download and change the audience. Click **Inactive** to restore the saved audience. **Remove** remains separate. Inactive files still reserve their filenames. Access settings stay in the database and do not travel with Excel downloads.

Excluded users and vetters cannot list, open or submit the dataset even if they own records. Existing row and field rules still apply to admitted users. Revocation releases affected locks immediately. Open screens check on focus and every 10 seconds while connected. The next confirmed denial discards unsaved browser edits and returns the user to the dashboard. A change to your group or role also closes the grid and discards unsaved edits so you can reopen it with current permissions. Excel export checks that every displayed row is still available. Already saved rows and downloaded copies remain.

ConduVet lets teams review and correct tabular data. Administrators upload an Excel workbook with records and a schema. Users and vetters can [review saved edits and export their current view](#reviewing-edits-and-exporting-to-excel). Administrators can also download a complete workbook for migration or restore.

---

## Table of Contents

- [How It Works](#how-it-works)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Setup — Docker (recommended)](#setup--docker-recommended)
- [Setup — Local Development](#setup--local-development)
- [First-Run Configuration](#first-run-configuration)
- [Excel File Format](#excel-file-format)
- [Admin Guide](#admin-guide)
- [User Guide](#user-guide)
- [Environment Variables](#environment-variables)
- [Automatic Backups](#automatic-backups)
- [Authentication & Security](#authentication--security)
- [License & Copyright](#license--copyright)

---

## How It Works

1. The admin uploads a **YAML config** (title, credentials) and a **users CSV** (`userid`, `name`, `password`, `email`, `group`, `role`) on first launch.
2. The admin uploads one or more **Excel workbooks**. Each workbook has a `Data` sheet (the records), a `Schema` sheet (field definitions, validation rules, help text), and an optional `Edit History` sheet (pre-existing audit trail).
3. Users log in and see the files assigned to them. They open a file, edit their records in a spreadsheet-like grid, and submit.
4. The grid enforces the schema in real time — field types, allowed values, length limits, and conditional requirements.
5. Every submitted change is written to the audit log. The admin can view reports, download the current data as Excel, and re-upload the file to a new instance at any time.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11, FastAPI 0.115 |
| Database | PostgreSQL 15, SQLAlchemy 2.x |
| Auth | JWT (OAuth2 password flow) |
| Background jobs | APScheduler 3.10 |
| Excel I/O | openpyxl 3.1 for server workbooks and ExcelJS 4.4 for grid exports |
| Frontend | React 18, Vite 5 |
| Data grid | AG Grid Community 32 |
| Styling | Tailwind CSS 3 |
| Containerisation | Docker + Docker Compose |

---

## Project Structure

```
ConduVet/
├── backend/
│   ├── main.py                   # FastAPI app, CORS, middleware, migrations
│   ├── database.py               # SQLAlchemy engine and session
│   ├── rate_limiter.py           # slowapi rate limiter
│   ├── auth/
│   │   ├── jwt.py                # Token creation and verification
│   │   └── ldap_stub.py          # Pluggable auth provider interface
│   ├── models/
│   │   └── db_models.py          # ORM models (6 tables)
│   ├── routers/
│   │   ├── admin.py              # /api/admin/* routes
│   │   ├── auth.py               # /api/auth/login
│   │   ├── data.py               # /api/files/* user routes
│   │   └── _helpers.py           # Shared helpers (field history logging, record response)
│   ├── services/
│   │   ├── excel_service.py      # Excel import / export (Data + Schema + Edit History)
│   │   ├── backup_service.py     # Scheduled backup jobs
│   │   ├── schema_parser.py      # Data type and depends-on parsing
│   │   ├── access_control.py     # Permission checks (roles, groups, visibility)
│   │   ├── session_service.py    # Session tracking and auto-logout
│   │   └── email_service.py      # PIN email delivery
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api.js                # Axios API client
│   │   ├── App.jsx               # Router, layout, auto-logout hook
│   │   ├── pages/
│   │   │   ├── AdminSetup.jsx
│   │   │   ├── AdminLogin.jsx
│   │   │   ├── AdminDashboard.jsx
│   │   │   ├── UserLogin.jsx
│   │   │   ├── UserDashboard.jsx
│   │   │   └── DataEntry.jsx     # AG Grid data entry with locking and vetting
│   │   ├── components/
│   │   │   ├── ContextPanel.jsx  # Field help + edit history
│   │   │   ├── GridStatusBar.jsx # Row-count status bar (total / filtered)
│   │   │   └── ReportViewer.jsx
│   │   ├── hooks/
│   │   │   ├── useEditHistory.js     # Shared markers and record filter
│   │   │   └── useSessionTimeout.js  # Inactivity-based auto-logout
│   │   └── utils/
│   │       ├── editHistory.js    # Saved field index
│   │       ├── viewExport.js     # Current view to Excel
│   │       └── schemaHelpers.jsx # Client-side type parsing, validation, boolean coercion
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
└── docker-compose.yml
```

> **Note:** `config.yaml` and `users.csv` are **not** repository files. They are prepared by the administrator and uploaded through the Admin Setup wizard (see [First-Run Configuration](#first-run-configuration)); the resulting configuration is stored in the database and the users CSV inside the backend container.

---

## Setup — Docker (recommended)

### Prerequisites

- Docker Desktop (or Docker Engine + Compose plugin)

### Steps

```bash
# 1. Clone or copy the project
cd /path/to/ConduVet

# 2. Set a strong secret key in docker-compose.yml
#    Change the SECRET_KEY value under the backend service; you could use the output of the below:
python3 -c 'import secrets; print(secrets.token_hex(32))'

# 3. Build and start all services
docker-compose up --build

# 4. Open the app
open http://localhost
```

The first time you open the app you will be redirected to `/admin/setup` to upload your configuration. See [First-Run Configuration](#first-run-configuration).

To stop:
```bash
docker-compose down          # keep data
docker-compose down -v       # also delete the database volume
```

---

## Setup — Local Development

### Prerequisites

- Python 3.11+
- Node.js 20+
- PostgreSQL 15 running locally

### Backend

```bash
cd backend

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start the API server
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/conduvet \
SECRET_KEY=dev-secret \
uvicorn main:app --reload --port 8000
```

The API will be at `http://localhost:8000`. Interactive docs are at `http://localhost:8000/docs`.

### Frontend

```bash
cd frontend

npm install
npm run dev
```

From `frontend/`, run `npm test` to check edit filtering and Excel output, then `npm run build` to verify the production bundle. ExcelJS loads on demand when a workbook is generated.

To check browser headers against a running production-style frontend, run `BASE_URL=http://localhost python3 tests/security_headers.py` from the repository root. Substitute the frontend origin if needed.

The dev server will be at `http://localhost:5173` and proxies all `/api` requests to the backend on port 8000.

---

## First-Run Configuration

When the database has no configuration, every page redirects to **Admin Setup** at `/admin/setup`.

### 1. Prepare `config.yaml`

```yaml
title: "My Instance Title"
admin_account: "admin"
admin_pass: "choose-a-strong-password"
backup_dir: "./backups"
auto_logout_minutes: 30

# User authentication mode for all users (required at setup):
#   "otp" — email PIN login (requires smtp_config below)
#   "password" — username/password login
user_auth_mode: "otp"

# Admin login IP allowlist. Each entry is an IPv4 pattern where '*' is a wildcard octet.
# Examples: "192.168.1.*" (single subnet), "10.0.*.*" (wider range), "*.*.*.*" (any IP).
admin_allowed_ips:
  - "*.*.*.*"  # Allow logins from any IP (set more restrictive patterns for security)

# PIN authentication settings
pin_expiration_minutes: 15          # How long PINs remain valid (in minutes)

# SMTP configuration for PIN email delivery
smtp_config:
  host: "smtp.gmail.com"             # SMTP server hostname (required)
  port: 587                          # SMTP server port (required)
  username: "your-email@gmail.com"   # SMTP username (required)
  password: "your-app-password"      # SMTP password (optional - omit for no-auth SMTP)
  use_tls: true                      # Use TLS for connection (optional, default: true)
```

| Key | Description | Required | Default |
|---|---|---|---|
| `title` | Shown in the header. | ✓ | — |
| `admin_account` | Username for the admin login at `/admin/login`. | ✓ | — |
| `admin_pass` | Admin password. Stored as a bcrypt hash. | ✓ | — |
| `user_auth_mode` | Login method for all users: `otp` (email PIN) or `password`. Exactly one method is offered on the login page and enforced server-side. `otp` requires a valid `smtp_config`. | ✓ (at setup) | `otp` (existing installs) |
| `backup_dir` | Directory where automatic Excel backups are written. Created if it does not exist. | ✓ | — |
| `auto_logout_minutes` | Inactivity timeout in minutes (range: 1–480). | optional | 30 |
| `admin_allowed_ips` | List of IPv4 patterns allowed to access the admin API (e.g., `["192.168.1.*", "10.0.0.1"]`). Entries are validated at setup: four dot-separated octets, each `*` or 0–255 without leading zeros; CIDR is not supported. Use `["*.*.*.*"]` to allow any IP. | optional | `["*.*.*.*"]` |
| `pin_expiration_minutes` | How long PINs remain valid (range: 1–1440 minutes). | optional | 15 |
| `smtp_config` | Email server configuration for PIN delivery. See below. | optional* | {} |

**SMTP Configuration Details (`smtp_config` section):**
- `host` — SMTP server hostname (e.g., `smtp.gmail.com`, `smtp.office365.com`) — **required**
- `port` — SMTP server port (typically 587 for TLS, 465 for SSL, 25 for no-auth) — **required**
- `username` — SMTP username/sender email — **required**
- `password` — SMTP password (use Gmail app passwords for Gmail accounts) — optional (omit for no-auth SMTP)
- `use_tls` — Use TLS encryption (optional, default: `true`)

**Note:** `smtp_config` is required when `user_auth_mode` is `"otp"` — setup and config updates reject that combination if SMTP `host`/`username` are missing. If you don't want to configure SMTP, use `user_auth_mode: "password"`.

**Example Configurations:**

*Gmail with App Password:*
```yaml
title: "My Instance"
admin_account: "admin"
admin_pass: "strong-password"
backup_dir: "./backups"
user_auth_mode: "otp"
pin_expiration_minutes: 15

smtp_config:
  host: "smtp.gmail.com"
  port: 587
  username: "your-email@gmail.com"
  password: "xxxx xxxx xxxx xxxx"  # 16-char app password from Google Account
  use_tls: true
```

*Office 365:*
```yaml
pin_expiration_minutes: 20

smtp_config:
  host: "smtp.office365.com"
  port: 587
  username: "your-email@company.com"
  password: "your-password"
  use_tls: true
```

*Custom SMTP Server (with authentication):*
```yaml
pin_expiration_minutes: 10

smtp_config:
  host: "mail.yourdomain.com"
  port: 587
  username: "noreply@yourdomain.com"
  password: "server-password"
  use_tls: true
```

*No-Auth SMTP Server (local or unauthenticated):*
```yaml
pin_expiration_minutes: 15

smtp_config:
  host: "mail.yourdomain.com"
  port: 25
  username: "noreply@yourdomain.com"
  # password: omitted for no-auth SMTP
  use_tls: false
```

### 2. Prepare `users.csv`

```
userid,name,password
Z1234,Jane Smith,abc123
Z5678,John Doe,xyz789
```

- `userid` — used as the login username and to match record ownership. Case-insensitive.
- `name` — display name shown after login.
- `password` — stored as a bcrypt hash on upload.
- `email` — dedicated email address used for sending the login PIN.
- `group` — record visibility/vetting group for the user. Use `ALL` for global visibility where supported.
- `role` — either `Normal` or `Vetter`.

### 3. Upload on the Setup page

Go to `/admin/setup`, upload both files, and click **Save Configuration**. You will be redirected to the admin login.

> The configuration can be updated at any time from the **Configuration** tab in the Admin Dashboard.

---

## Excel File Format

Every workbook uploaded by the admin must contain the following sheets.

### Sheet: `Data` (required)

The records to be reviewed. First row is the header. Required system columns:

| Column | Description |
|---|---|
| `Owner` | User ID of the record owner, or `ALL` for all users. Hidden from users. |
| `Group` | Group used to determine which vetters can see and vet the record. `ALL` means all vetters can see and vet it. Hidden from users. |
| `Last Updated` | Auto-populated on submit. Format: `DD/MM/YYYY HH:MM:SS`. |
| `Record Status` | `New`, `Updated`, `Old`, or `Archived`. Existing records default to `Old` on upload. |

All other columns are defined by the Schema sheet.

### Sheet: `Schema` (required)

One row per data field.

| Column | Description |
|---|---|
| `Field Name` | Must exactly match a column header in the Data sheet. |
| `Description` | Markdown-formatted help text shown in the context panel. |
| `Data Type` | See type syntax below. |
| `Sample Data` | Example value shown to the user. |
| `Depends on` | Conditional requirement rule (see below). |
| `Accept Null Values` | `Yes` or `No`. |
| `Protected` | `Yes` or `No` (optional, default `No`). If `Yes`, the field is read-only for record owners on existing records. |

#### Data Type Syntax

| Syntax | Editor |
|---|---|
| `Text (255)` | Text input, max 255 characters |
| `Number (0,100)` | Numeric input, value must be in [0, 100] |
| `List (A,B,C)` | Single-select dropdown |
| `Multiple (A,B,C)` | Multi-select; stored as comma-separated values |
| `Boolean` | Checkbox (true/false). Accepts `true`/`false`, `1`/`0`, `yes`/`no` |
| `Time (HH:MM)` or `Time (HH:MM:SS)` | 24-hour time with two digits per component, e.g. `08:05` or `17:30:45`. |
| `Date (format)` | Date picker with flexible format. Supports: `dd`, `mm`, `yyyy` with separators `/`, `:`, `-`, `.`, or space. Examples: `DD/MM/YYYY`, `YYYY-MM-DD`, `DD.MM.YYYY` |
| `Date (format)` with time | Datetime picker. Additionally supports: `HH`, `MM`, `SS`. Examples: `DD/MM/YYYY HH:MM:SS`, `YYYY-MM-DD HH:MM` |

#### Depends On Syntax

Makes a field conditionally required based on the value of another field.

```
FieldName = value
FieldName = value1 or value2
```

### Sheet: `Edit History` (optional)

If present, this sheet is imported as the initial edit history for the dataset. Columns:

| Column | Description |
|---|---|
| `Record ID` | Original record ID (remapped to new IDs on import) |
| `Field Name` | Field that was changed |
| `Old Value` | Previous value |
| `New Value` | New value |
| `Changed By` | User ID |
| `Changed At` | Timestamp |

The **Files → Download** workbook and automatic backups include this sheet. A grid export contains only the **Data** sheet.

---

## Admin Guide

Access the admin interface at `/admin/login` (link in the top-right corner of every page).

### Files Tab

**Uploading a file**

1. Click **Upload Excel File** or drag a workbook onto the drop zone.
2. The app validates that both sheets exist and that every Schema field matches a Data column.
3. If an `Edit History` sheet is present, it is imported as the audit trail for the dataset.
4. Field-level error messages are shown if validation fails.
5. On success, the file appears in the file list with its record count.

**Managing files**

| Action | Effect |
|---|---|
| **View / Edit** | Opens the AG Grid for that file. Admins see all records (not filtered by owner) with the Owner and Group columns editable. Admins can delete any individual record by clicking the trash icon (🗑️) in the rightmost column of each row. Deletions are confirmed and recorded in the audit trail. |
| **Download** | Downloads the current state as an Excel workbook (Data + Schema + Edit History sheets). |
| **Remove** | Soft-deletes the file (data is retained in the database). |

### Reports Tab

**System-Wide Reports** (no file selection required):

| Report | Columns | Description |
|---|---|---|
| Currently Logged In Users | User ID, Name, Logged In At | Shows all active sessions. A user may appear more than once if they are logged in from multiple devices. Sorted by most recent login. |

**File-Specific Reports** (select a file first):

| Report | Columns | Description |
|---|---|---|
| By User | Owner, Total, New, Updated, Old, Archived | Record counts per owner, broken down by status |
| By Record | ID, Owner, Status, Last Updated, Field Changes | Per-record details with edit count |

Each report renders as a table on screen and can be downloaded as Excel.

### Configuration Tab

Upload a new `config.yaml` to update the title, admin credentials, backup directory, or auto-logout timeout. Optionally upload a new `users.csv` to replace the user list.

**Reset All Data**

The Configuration tab includes a **Reset All Data** button (in the Danger Zone section). This permanently deletes all datasets, user accounts, and the current configuration, returning the app to its initial unconfigured state. A confirmation step is required. After a successful reset, you are redirected to the setup page.

---

## User Guide

### Logging In

Go to the app's root URL. Enter your **User ID** and **Password** and click **Login**.

### Choosing a File

After login you will see one button for each active data file. Click a button to open that file.

### Editing Records

The data entry page shows your assigned records in a spreadsheet grid.

- **Navigate** with Tab, arrow keys, or by clicking a cell.
- **Edit** by clicking or typing in a focused cell.
- **Boolean fields** appear as checkboxes — click to toggle.
- **Red cells** indicate a validation error. Hover over the cell for the error message.

The **context panel** at the bottom shows:
- **Left** — field description (Markdown) and a sample value.
- **Right** — the edit history for that field: who changed it, when, and the old → new value. Also shows lock status if the record is locked.

### Reviewing edits and exporting to Excel

Users, vetters and admins share the same grid controls. The action row starts with **+ Add Record**, followed by **Show Edits**, **Edited Only**, **Export to Excel** and **Submit** (**Save All** for admins).

- **Edited Only** limits the grid to records with saved field or Record Status changes. It combines with column filters. A new row alone does not qualify.
- **Show Edits** marks changed cells with yellow corner triangles, including changes later reversed. It works independently of the row filter.
- **Export to Excel** downloads all matching rows in grid order, including those outside the viewport. The single Data sheet contains visible data columns. With Show Edits on, edited cells have yellow fill and red text. The workbook omits edit history and action buttons.

Confirm the prompt to include visible unsaved changes, or cancel the download. Exporting does not submit edits. For a re-uploadable workbook with Schema and Edit History, use **Files → Download** as an administrator.

### Vetting & Vetted-Lock

- The **Vetted** checkbox (on records in your group) lets you mark a record as approved.
- Once **Vetted = true**, the record owner **cannot edit any fields** until you uncheck it. You (the vetter) retain full edit access for records in your group.
- Record Status is editable by the owner only when the record is not vetted; you can always edit it for records in your group.

### Record Locking

When you start editing a record it is automatically locked to prevent conflicting changes from other users. The lock is released when you submit, log out, or your session times out.

### Adding a Record

Click **+ Add Record** to insert a new empty row. The row is owned by your user ID and has status `New`.

### Submitting

Click **Submit** at the top of the grid. Full validation runs before saving. Fix any highlighted errors and resubmit. On success you are returned to the file selection screen.

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql://conduvet:conduvet@db:5432/conduvet` | PostgreSQL connection string. |
| `SECRET_KEY` | `conduvet-secret-key-change-in-production` | JWT signing key. **Must be changed in production.** |
| `CORS_ORIGINS` | `*` | Comma-separated list of allowed origins, or `*` for all. |
| `PIN_EXPIRATION_MINUTES` | (from config.yaml) | Optional override for PIN expiration. Normally configured in `smtp_config.pin_expiration_minutes`. |

**Note:** SMTP configuration (host, port, username, password, TLS) is no longer set via environment variables. Configure it in `config.yaml` under the `smtp_config` section during admin setup or via the Configuration tab in the Admin Dashboard.

Set these in `docker-compose.yml` (under `backend.environment`) or as shell environment variables for local development.

---

## Automatic Backups

- A backup job runs every **2 hours** for each active data file.
- Each backup is a full Excel export (Data + Schema + Edit History sheets).
- A maximum of **24 backups per file** are kept. The oldest is deleted when the 25th is written.
- Backup filenames: `{display_name}_{YYYYMMDD_HHMM}.xlsx`
- The backup directory is set via `backup_dir` in `config.yaml` and created automatically if it does not exist.

---

## Authentication & Security

### Optional trusted reverse proxy

All Compose files default to ignoring forwarded client addresses for admin access.
For a single trusted reverse proxy, set `TRUSTED_PROXY_IP` in the server's Compose
`.env` file to the proxy address seen by Nginx. For example, if verified by IT:

```dotenv
TRUSTED_PROXY_IP=192.0.2.1
```

Only enable this when that peer is a controlled HTTP proxy that overwrites
`X-Forwarded-For` or appends the verified client address. A shared NAT gateway
does not qualify. Keep the backend private and list the workstation IP in
`admin_allowed_ips`. Nginx trusts only the configured peer and uses the
rightmost untrusted address. Only a single dotted-decimal IPv4 address is
accepted. Invalid settings stop the frontend at startup.

Run `docker compose up -d --build --no-deps frontend` after installing this change.
For later changes, recreate the frontend with `docker compose up -d --no-deps --force-recreate frontend`.
Remove the setting or leave it empty to disable trust. Check `docker compose logs -f frontend`
from two workstations and verify only the allowed address reaches admin authentication.

### Browser policies

The production frontend image uses `frontend/nginx.conf`. Nginx sends an enforced Content-Security-Policy with same-origin scripts and API connections. Permissions-Policy disables camera, microphone and geolocation. Both headers apply to error responses too. The Vite development server does not use this Nginx configuration.

### Login Methods

ConduVet supports two authentication methods. The administrator selects **exactly one** for the whole instance at setup time via `user_auth_mode` in `config.yaml` (`otp` or `password`). The login page offers only the selected method, and the server rejects the other one at the API level, so the choice cannot be bypassed.

1. **PIN-Based Email Authentication (`user_auth_mode: "otp"`)**
   - Users enter their User ID on the login page
   - A random 5-digit PIN is sent to the email address stored for that user in `users.csv`
   - Users enter the PIN to log in
   - PINs expire after `pin_expiration_minutes` (default: 15 minutes, configured in config.yaml)
   - Requires SMTP configuration in `config.yaml` under the `smtp_config` section; setup rejects `otp` without a usable SMTP config

2. **Password Authentication (`user_auth_mode: "password"`)**
   - Users enter their User ID and password on the login page
   - Passwords are stored as bcrypt hashes; plaintext is never persisted

The **admin account always logs in with a password** (IP-restricted via `admin_allowed_ips`), regardless of `user_auth_mode`. To switch modes later, re-upload the config YAML with a different `user_auth_mode` value from the admin dashboard.

### General Security

- The grid and edit-history APIs require the appropriate user or admin token. The configuration status endpoint is public.
- **Admin IP allowlist** applies to admin routes including login, with exceptions for `/api/admin/status` and `/api/admin/setup`. Keep the backend behind the frontend proxy so the application receives the expected client IP.

- User and admin tokens expire after **8 hours**.
- The authentication logic is behind a pluggable `AuthProvider` interface (`backend/auth/ldap_stub.py`). The default implementation checks bcrypt hashes against the database. To switch to LDAP or SAML, implement the provider interface — no other code needs to change.
- **Rate limiting** is applied to login endpoints via slowapi to prevent brute-force attacks.

> **Production checklist**
> - Set `SECRET_KEY` to a long random string.
> - Restrict `CORS_ORIGINS` to your actual domain.
> - Change the default PostgreSQL password in `docker-compose.yml`.
> - Place the app behind HTTPS (reverse proxy such as nginx or Caddy).

---

## License & Copyright

(c) 2026-2027 Sinan Salman, Ph.D.

ConduVet is released under the GPLv3 license, which is available at [GNU](https://www.gnu.org/licenses/gpl-3.0.html).
