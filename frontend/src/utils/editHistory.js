// The API returns distinct [record ID, field name] pairs, including row events.
export function buildEditIndex(pairs) {
  const index = new Map()
  for (const [id, field] of pairs) {
    if (id == null || !field || field === '_ROW_ADDED' || field === '_ROW_DELETED') continue
    const key = String(id)
    if (!index.has(key)) index.set(key, new Set())
    index.get(key).add(field)
  }
  return index
}

export function passesEditFilter(index, enabled, id) {
  return !enabled || index.has(String(id))
}
