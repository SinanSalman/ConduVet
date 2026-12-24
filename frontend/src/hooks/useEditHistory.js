import { useCallback, useEffect, useRef, useState } from 'react'
import { getEditedFields, getAdminEditedFields } from '../api'
import { buildEditIndex, passesEditFilter } from '../utils/editHistory'

// One instance per keyed data-entry screen. Keep AG Grid callbacks stable.
export default function useEditHistory(gridRef, fileId, isAdmin) {
  const state = useRef({ index: new Map(), showEdits: false, editedOnly: false })
  const [view, setView] = useState(state.current)
  const [loading, setLoading] = useState(false)
  const [failure, setFailure] = useState(null)
  const pending = useRef(null)
  const mounted = useRef(false)

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
      pending.current = null
    }
  }, [])

  const apply = useCallback(patch => {
    const previous = state.current
    const next = { ...previous, ...patch }
    state.current = next
    setView(next)
    const api = gridRef.current?.api
    if (next.editedOnly !== previous.editedOnly || (next.editedOnly && patch.index)) {
      api?.onFilterChanged()
    }
    if (next.showEdits !== previous.showEdits || (next.showEdits && patch.index)) {
      api?.refreshCells({ force: true })
    }
  }, [gridRef])

  const load = useCallback(async (enable = null, afterSave = false) => {
    if (!mounted.current || (pending.current && !afterSave)) return
    const request = { enable }
    pending.current = request
    setLoading(true)
    try {
      const pairs = await (isAdmin ? getAdminEditedFields : getEditedFields)(fileId)
      if (pending.current !== request) return
      apply({ index: buildEditIndex(pairs), ...(enable && { [enable]: true }) })
      setFailure(null)
    } catch {
      if (pending.current === request) setFailure({ enable })
    } finally {
      if (pending.current === request) {
        pending.current = null
        setLoading(false)
      }
    }
  }, [apply, fileId, isAdmin])

  const refresh = useCallback((afterSave = false) => {
    const { showEdits, editedOnly } = state.current
    if (showEdits || editedOnly || (afterSave && pending.current)) {
      return load(pending.current?.enable, afterSave)
    }
  }, [load])

  const resetPending = useCallback(() => {
    pending.current = null
    setLoading(false)
    setFailure(null)
  }, [])

  const toggle = useCallback(key => {
    const current = state.current
    // Always reload on first activation, even if a previous session cached history.
    if (!current.showEdits && !current.editedOnly) return load(key)
    apply({ [key]: !current[key] })
    if (!state.current.showEdits && !state.current.editedOnly) resetPending()
  }, [apply, load, resetPending])

  const isCellEdited = useCallback((id, field) =>
    state.current.showEdits && !!state.current.index.get(String(id))?.has(field), [])
  const isExternalFilterPresent = useCallback(() => state.current.editedOnly, [])
  const doesExternalFilterPass = useCallback(node =>
    passesEditFilter(state.current.index, state.current.editedOnly, node.data?.id), [])
  const revealNewRecord = useCallback(() => {
    // A slow first activation must not filter out a just-created draft.
    if (pending.current?.enable === 'editedOnly') resetPending()
    if (state.current.editedOnly) {
      apply({ editedOnly: false })
      if (!state.current.showEdits) resetPending()
    }
  }, [apply, resetPending])

  return { ...view, loading, failure, toggle, refresh, retry: () => load(failure?.enable),
    isCellEdited, isExternalFilterPresent, doesExternalFilterPass, revealNewRecord }
}
