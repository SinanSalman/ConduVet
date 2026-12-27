import test from 'node:test'
import assert from 'node:assert/strict'
import { accessPreview, setScope } from '../src/utils/datasetAccess.js'

test('switching to ALL clears individual choices and requires a fresh selection on return', () => {
  const all = setScope(true)
  assert.deepEqual(all, ['ALL'])
  const draft = setScope(false)
  assert.deepEqual(draft, [])
  assert.equal(accessPreview(['ALL'], draft, ['AUH'], '').valid, false)
})

test('search preserves selections, unavailable names and revocation preview', () => {
  const draft = ['AUH', 'OLD']
  const view = accessPreview(['ALL'], draft, ['AUH', 'DXB'], 'dx')
  assert.deepEqual(view.visible, ['DXB'])
  assert.deepEqual(draft, ['AUH', 'OLD'])
  assert.deepEqual(view.lost, ['DXB'])
  assert.deepEqual(accessPreview(['OLD'], draft, ['AUH'], '').visible, ['AUH', 'OLD'])
  assert.deepEqual(accessPreview(['DXB'], ['AUH'], ['AUH'], '').lost, ['DXB'])
})

import { monitorAccess } from '../src/utils/datasetSession.js'

test('row-only 404 and outage keep drafts, failed rechecks block export', async () => {
  let denied = false
  let checks = 0
  const monitor = monitorAccess(async () => {
    if (++checks === 2) throw new Error('offline')
  }, () => { denied = true })
  await monitor.missing('Record not found')
  assert.equal(await monitor.verify(), false)
  assert.equal(checks, 2)
  assert.equal(denied, false)
  assert.equal(await monitor.verify(), true)
})

test('revocation is terminal even with late replies and repeated denials', async () => {
  let resolve
  let notices = 0
  const monitor = monitorAccess(() => new Promise(done => { resolve = done }), () => notices++)
  const pending = monitor.verify()
  monitor.missing('File not found')
  monitor.missing('File not found')
  resolve()
  assert.equal(await pending, false)
  assert.equal(notices, 1)
  assert.equal(monitor.signal.aborted, true)
})

test('rechecking a resumed tab catches denial and ignores disposed sessions', async () => {
  let notices = 0
  const check = async () => { throw { response: { status: 404, data: { detail: 'File not found' } } } }
  const monitor = monitorAccess(check, () => notices++)
  assert.equal(await monitor.verify(), false)
  const old = monitorAccess(check, () => notices++)
  old.dispose()
  assert.equal(await old.verify(), false)
  assert.equal(notices, 1)
})

test('all to named groups warns even when every named group is selected', () => {
  assert.equal(accessPreview(['ALL'], ['AUH'], ['AUH'], '').dropsUnnamed, true)
})

test('a changed profile or missing row blocks cached exports', async () => {
  const { sameProfile, canExport } = await import('../src/utils/datasetSession.js')
  const access = { group: 'DXB', role: 'Vetter', record_ids: [1, 2] }
  assert.equal(sameProfile(access, 'AUH', 'Vetter'), false)
  assert.equal(sameProfile(access, 'DXB', 'Normal'), false)
  assert.equal(canExport(access, [1, 3]), false)
  assert.equal(canExport(access, [2, 1]), true)
})
