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
  async function verify() {
    if (signal.aborted) return false
    try {
      await check(signal)
      return !signal.aborted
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
