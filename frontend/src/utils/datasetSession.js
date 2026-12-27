// A monitor belongs to one mounted dataset. Aborting invalidates late replies.
export function monitorAccess(check, onDenied) {
  const controller = new AbortController()
  const { signal } = controller
  const dispose = () => controller.abort()
  function deny() {
    if (signal.aborted) return
    dispose()
    onDenied()
  }
  async function verify(rowIds) {
    if (signal.aborted) return false
    try {
      const access = await check(signal, !!rowIds)
      return !signal.aborted && (!rowIds || canExport(access, rowIds))
    } catch (error) {
      if (error.response?.status === 404 && error.response.data?.detail === 'File not found') deny()
      return false
    }
  }
  function missing(detail) {
    if (detail === 'File not found') return deny()
    return verify()
  }
  return { verify, missing, signal, dispose }
}

export function sameProfile(access, group, role) {
  return access.group === group && access.role === role
}

export function canExport(access, rowIds) {
  if (!Array.isArray(access?.record_ids)) return false
  const visible = new Set(access.record_ids)
  return rowIds.every(id => visible.has(id))
}
