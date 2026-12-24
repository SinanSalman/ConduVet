import test from 'node:test'
import assert from 'node:assert/strict'
import { buildEditIndex, passesEditFilter } from '../src/utils/editHistory.js'

test('saved fields qualify once regardless of markers, row events do not', () => {
  const index = buildEditIndex([[1,'Name'], [1,'Name'], [2,'_ROW_ADDED'],
    [3,'Record Status'], [null,'_ROW_DELETED'], [4,''], [5,'_ROW_DELETED']])
  assert.deepEqual([...index.keys()], ['1','3'])
  assert.deepEqual([...index.get('1')], ['Name'])
  assert.ok(index.get('3').has('Record Status'))
  assert.ok(passesEditFilter(index, false, 2))
  assert.ok(!passesEditFilter(index, true, 2))
  assert.ok(passesEditFilter(index, true, 1))
  assert.ok(passesEditFilter(index, true, '3'))
})
