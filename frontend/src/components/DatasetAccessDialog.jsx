import React, { useEffect, useRef, useState } from 'react'
import { getAccessGroups } from '../api'
import { accessPreview, setScope } from '../utils/datasetAccess'

export default function DatasetAccessDialog({ file, onClose, onSave, saving, error, conflict, reload }) {
  const dialog = useRef(null)
  const [groups, setGroups] = useState(null)
  const [failed, setFailed] = useState(false)
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState(file.allowed_groups)
  const all = selected.includes('ALL')
  const { visible, valid, lost, dropsUnnamed } = accessPreview(file.allowed_groups, selected, groups || [], search)

  useEffect(() => {
    const node = dialog.current
    node.showModal()
    let live = true
    getAccessGroups().then(data => { if (live) setGroups(data) })
      .catch(() => { if (live) setFailed(true) })
    return () => { live = false; node.close() }
  }, [])

  function choose(allGroups) {
    setSelected(setScope(allGroups))
    setSearch('')
  }

  return (
    <dialog ref={dialog} aria-labelledby="access-title"
      onCancel={e => { e.preventDefault(); if (!saving) onClose() }}
      className="m-auto rounded-xl shadow-xl p-6 w-[min(28rem,94vw)] max-h-[90vh] text-sm text-gray-800 backdrop:bg-gray-900/50">
      <h2 id="access-title" className="text-lg font-semibold">Manage access</h2>
      <p className="text-gray-500 break-words mb-4">{file.display_name || file.filename}</p>
      <fieldset disabled={saving || conflict} className="space-y-3">
        <legend className="sr-only">Dataset audience</legend>
        <label className="flex gap-2"><input type="radio" name="scope" checked={all}
          onChange={() => choose(true)} />All groups (ALL)</label>
        <label className="flex gap-2"><input type="radio" name="scope" checked={!all}
          onChange={() => choose(false)} />Selected groups only</label>
        {!groups && !failed && <p>Loading groups…</p>}
        {failed && <p role="alert" className="text-red-700">Could not load groups. Close and try again.</p>}
        {!all && groups && <>
          <input type="search" aria-label="Search groups" placeholder="Search groups"
            value={search} onChange={e => setSearch(e.target.value)}
            className="w-full border border-gray-300 rounded-lg px-3 py-2" />
          <div className="max-h-44 overflow-auto">
            {visible.map(group => (
              <label key={group} className="flex gap-2 items-center py-1.5 break-all">
                <input type="checkbox" checked={selected.includes(group)}
                  onChange={e => setSelected(e.target.checked
                    ? [...selected, group] : selected.filter(g => g !== group))} />
                {group}{!groups.includes(group) && ' (unavailable)'}
              </label>
            ))}
            {!visible.length && <p>No matching groups.</p>}
          </div>
        </>}
        <p className="rounded-lg p-3 bg-blue-50 text-blue-900 break-words" aria-live="polite">
          {!valid ? 'Select at least one group.' : <>
            {file.user_access_enabled ? 'Visible to' : 'Inactive. On reactivation, visible to'}
            {' '}{all ? 'all groups' : selected.join(', ')} and admins.
          </>}
        </p>
        {file.user_access_enabled && valid && (lost.length > 0 || dropsUnnamed) &&
          <p className="bg-amber-50 text-amber-900 rounded-lg p-3 break-words">
            {lost.length > 0 && <>{lost.join(', ')} will lose access immediately. </>}
            {dropsUnnamed && <>Users without a named group will lose access immediately. </>}
            Locks will be released and unsaved edits discarded.
          </p>}
      </fieldset>
      {error && <p role="alert" className="mt-3 text-red-700">{error}</p>}
      <div className="flex justify-end gap-3 mt-5">
        <button disabled={saving} onClick={onClose} className="px-3 py-2 rounded-lg bg-gray-100">Cancel</button>
        <button disabled={!conflict && (saving || !valid || !groups)}
          className="px-4 py-2 rounded-lg bg-blue-600 text-white disabled:opacity-50"
          onClick={() => conflict ? reload() : onSave({ allowed_groups: selected })}>
          {conflict ? 'Reload files' : saving ? 'Saving…' : 'Save access'}
        </button>
      </div>
    </dialog>
  )
}
