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
