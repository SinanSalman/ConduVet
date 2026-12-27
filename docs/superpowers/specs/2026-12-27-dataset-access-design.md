# Dataset visibility by group

## Intent and decisions

Keep unrelated datasets off users’ dashboards and prevent access through saved links. Every new upload and every existing dataset at migration starts with ALL. Existing active/inactive rules still apply. Admins retain their current privileges. Group membership determines admission only. Once admitted, users and vetters retain the existing record, field, lock, vetting and deletion rules. A record owner or vetter outside the selected groups has no exception.

## Approaches

The chosen design stores access in the database. It allows immediate changes without editing workbooks. Workbook settings could travel with downloads but conflict with the open default on new uploads. YAML would require configuration updates for routine changes. Separate read and write lists would duplicate existing record permissions.

The selected file-card dialog keeps the Files tab compact and focuses on one dataset. The alternative inline editor kept other cards visible but took space beneath the list.

## Admin experience

Each file card shows ALL or the saved group names and a Manage access button. The dialog identifies the dataset and offers two mutually exclusive choices.

    Manage access                 Faculty Workload
    ( ) All groups (ALL)
    (•) Selected groups only
    [ Search groups … ]
    [✓] AUH     [ ] DXB     [ ] FINANCE
    Visible to AUH and admins
    DXB will lose access immediately. Unsaved edits will be discarded.
                          Cancel    Save access

Populate the searchable checklist from distinct registered group names, excluding blank and ALL. Search never clears selections. ALL clears individual selections. Require at least one group in restricted mode. Preview the resulting audience and warn about removed groups, lock release and lost edits before saving. Cancel or Escape discards the draft. Show failures without changing badges. Refresh badges on success. If another admin changed access, require a reload before overwriting.

## Proposed implementation decisions

- Add a non-null JSONB allowed_groups list to DataFile with a database and application default of ["ALL"]. Use the existing startup migration pattern and preserve configured restrictions on restart. Only ["ALL"] means unrestricted. Otherwise match the user's current normalized group exactly. A user whose group value is ALL or missing gains no special access. Reject empty, mixed, malformed or unknown new selections. Normalize case and whitespace and deduplicate. Invalid stored settings deny ordinary access.
- Extend the authenticated admin file listing with saved groups. Provide the registered group choices and an admin-only access update under the existing admin guards. Compare the submitted prior selection against the stored value under a transaction lock. Preserve stale group names after a user CSV replacement, label them unavailable, permit removal and never silently broaden access. Reusing a group name restores its membership. A new upload has its own policy even with the same filename.
- Filter the user file list on the server. Apply one shared check before returning any file-specific result or acting on records, using current database membership. Missing, inactive and unauthorized files return the same 404 response. Cover schema, records, edited fields, history, new and copied rows, submissions, deletes, locks and unlocks. Constrain record IDs to that dataset. Keep existing admin routes separate.
- Serialize access changes with writes on the same dataset. Recheck authorization before mutation under the lock so no revoked write can commit after revocation. Release locks of newly excluded users in the same transaction, preserving unrelated locks. Apply equivalent cleanup when replacing the user roster, including removed users. A failed update rolls back both changes.
- Refresh open dashboards and grids at the existing 10-second grid interval and on focus. Server denial begins at commit. On the first access denial, stop polling, cancel pending work, discard local edits and cached rows/history, suppress navigation prompts and return to the refreshed dashboard with a notice. Treat temporary connectivity failures separately. A fresh unauthorized link gets a generic unavailable message.
- The current Excel view export runs in the browser. Recheck access before starting a download, cancel pending exports on revocation and block export if verification fails. No system can recall already delivered data. Offline or suspended tabs cannot guarantee immediate screen closure. Recheck before resuming access. No push infrastructure, workbook format changes or new group administration.

Revocation discards only unsubmitted browser changes. ConduVet commits a new empty record immediately when a user adds or copies a row. Preserve that committed row and its history. A missing record within a still-accessible file should trigger a file access check before discarding edits, since another user might simply have deleted that row.

## Acceptance checks

Test migration twice, upload defaults, ALL reset, rejected selections, stale edits and roster replacement. Exercise allowed and denied groups including vetters and owners across every user route, direct links, cross-file IDs and browser export. Verify existing permissions within allowed datasets and admin access. Use two sessions to revoke DXB while AUH retains access. Check immediate server denial, lock cleanup, concurrent submissions, notification and dashboard removal on refresh. Verify network errors alone never discard edits. Test dialog search, warning, save and cancel. Leave endpoint payload details, component factoring and test fixtures to the implementer.
