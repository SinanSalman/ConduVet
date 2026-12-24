import test from 'node:test'
import assert from 'node:assert/strict'
import { fieldAccess } from '../src/utils/fieldAccess.js'

const shared = { owner: ' all ' }

test('shared and personally owned records respect protection and vetting', () => {
  for (const row of [shared, { owner: 'SAM' }]) {
    assert.equal(fieldAccess(row, 'sam', false, false, false, false), 'editable')
    assert.equal(fieldAccess(row, 'sam', false, false, true, false), 'protected')
    assert.equal(fieldAccess(row, 'sam', false, true, false, false), 'readonly')
  }
  assert.equal(fieldAccess({ owner: 'OTHER', group: 'ALL' }, 'sam'), 'readonly')
  assert.equal(fieldAccess(shared, ''), 'readonly')
})

test('active locks apply even to privileged users', () => {
  const locked = { ...shared, is_locked: true, locked_by: 'SAM' }
  assert.equal(fieldAccess(locked, 'SAM'), 'editable')
  assert.equal(fieldAccess(locked, 'OTHER'), 'locked')
  assert.equal(fieldAccess(locked, 'OTHER', true), 'locked')
})

test('privileged and newly created record exceptions remain available', () => {
  assert.equal(fieldAccess(shared, 'SAM', true, true, true, false), 'editable')
  assert.equal(fieldAccess({ owner: 'SAM' }, 'SAM', false, false, true, true), 'editable')
})
