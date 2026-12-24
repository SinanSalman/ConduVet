// Shared ownership grants field edits only. Vetting and deletion have separate rules.
export function fieldAccess(row, userId, privileged, vetted, protectedField, isNew) {
  if (row?.is_locked && row.locked_by !== userId) return 'locked'
  if (privileged) return 'editable'
  const owner = String(row?.owner || '').trim().toUpperCase()
  const user = String(userId || '').trim().toUpperCase()
  if (!user || vetted || (owner !== 'ALL' && owner !== user)) return 'readonly'
  if (protectedField && !isNew) return 'protected'
  return 'editable'
}
