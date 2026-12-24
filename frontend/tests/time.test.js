import assert from 'node:assert/strict'
import test from 'node:test'
import { readFileSync } from 'node:fs'
import { transformWithEsbuild } from 'vite'

const source = readFileSync(new URL('../src/utils/schemaHelpers.jsx', import.meta.url), 'utf8')
const { code } = await transformWithEsbuild(source, 'schemaHelpers.jsx')
const { parseDataType, validateCell, formatTime } = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'))

test('24-hour time fields enforce the declared precision and clock ranges', () => {
  for (const [format, valid, invalid] of [
    ['HH:MM', ['00:00', '23:59'], ['24:00', '12:60', '8:05', '08:05:00']],
    ['HH:MM:SS', ['00:00:00', '23:59:59'], ['24:00:00', '01:60:00', '12:59:60', '08:05']],
  ]) {
    const field = { field_name: 'Start', data_type: 'Time (' + format + ')', accept_null: false }
    assert.equal(parseDataType(field.data_type.toLowerCase()).time_format, format)
    for (const value of valid) assert.equal(validateCell(value, field, {}), null)
    for (const value of invalid) assert.ok(validateCell(value, field, {}).includes(format))
    assert.ok(validateCell('', field, {}))
    assert.equal(validateCell('', { ...field, accept_null: true }, {}), null)
  }
})

test('legacy Excel times lose only redundant zero seconds', () => {
  assert.equal(formatTime('08:05:00', 'HH:MM'), '08:05')
  assert.equal(formatTime('08:05:01', 'HH:MM'), '08:05:01')
  assert.equal(formatTime('08:05:00', 'HH:MM:SS'), '08:05:00')
})
