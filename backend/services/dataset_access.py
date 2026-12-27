"""Dataset admission precedes all record-level permissions."""
from services.access_control import normalize_tag, record_visible_to_user


def migrate_access(conn):
    conn.exec_driver_sql("""
        ALTER TABLE data_files
        ADD COLUMN IF NOT EXISTS allowed_groups JSONB NOT NULL DEFAULT '["ALL"]',
        ADD COLUMN IF NOT EXISTS user_access_enabled BOOLEAN NOT NULL DEFAULT TRUE,
        ADD COLUMN IF NOT EXISTS access_revision INTEGER NOT NULL DEFAULT 0
    """)


def can_access(file, group):
    if not file.is_active or not file.user_access_enabled:
        return False
    groups = file.allowed_groups
    if groups == ["ALL"]:
        return True
    return (isinstance(groups, list) and
            all(isinstance(g, str) and g and g == normalize_tag(g) and g != "ALL" for g in groups)
            and normalize_tag(group) in groups)


def validate_groups(groups, registered, previous):
    if not isinstance(groups, list) or not groups or any(
        not isinstance(g, str) or not g.strip() for g in groups
    ):
        raise ValueError("Select at least one group.")
    names = list(dict.fromkeys(normalize_tag(g) for g in groups))
    if names == ["ALL"]:
        return names
    if "ALL" in names:
        raise ValueError("ALL cannot be combined with other groups.")
    if any(g not in registered and g not in previous for g in names):
        raise ValueError("Unknown group. Reload the group list.")
    return names


def release_excluded_locks(db, files):
    """Caller holds the dataset locks. Resolve owners using the current roster."""
    from models.db_models import AppUser, DataRecord

    policies = {file.id: file for file in files}
    if not policies:
        return
    locks = db.query(DataRecord, AppUser).outerjoin(
        AppUser, AppUser.userid == DataRecord.locked_by
    ).filter(DataRecord.file_id.in_(policies), DataRecord.is_locked.is_(True))
    for record, user in locks:
        if (not user or not can_access(policies[record.file_id], user.group_name)
                or not record_visible_to_user(record, user.userid, user.group_name, user.role)):
            record.is_locked = False
            record.locked_by = record.locked_at = None
