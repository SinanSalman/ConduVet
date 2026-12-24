import test from 'node:test'
import assert from 'node:assert/strict'
import ExcelJS from 'exceljs'
import { snapshotView, writeViewXlsx, exportFilename } from '../src/utils/viewExport.js'
import { buildEditIndex } from '../src/utils/editHistory.js'

const fields = ['copy','data.ID','data.Name','data.Text','record_status','data.Date','data.Flag','data.N','delete']
const values = [
  {id:2, data:{ID:'0012', Name:'', Text:'=1+1', Date:'2026-01-02', Flag:false, N:0, Hidden:'secret'}, record_status:'Old'},
  {id:1, data:{ID:'0001', Name:'Jane'}, record_status:'Updated'},
]
const api = {
  getAllDisplayedColumns: () => fields.map(field => ({
    getColDef: () => ({field, headerName: field === 'record_status' ? 'Record Status' : field.slice(5),
      valueFormatter: field === 'data.Date' ? () => '02 Jan 2026' : undefined}),
  })),
  forEachNodeAfterFilterAndSort: fn => values.forEach(data => fn({data})),
  getCellValue({rowNode:{data},colKey,useFormatter}) {
    const {field, valueFormatter} = colKey.getColDef()
    return useFormatter ? valueFormatter() : field.startsWith('data.') ? data.data[field.slice(5)] : data[field]
  },
}
const index = buildEditIndex([[2,'Name'], [2,'Hidden'], [1,'Record Status'], [3,'Text']])
for (const markers of [true,false]) {
  test('round trip visible sorted data, markers ' + markers, async () => {
    const snapshot = snapshotView(api, index, markers)
    assert.deepEqual(snapshot.headers, ['ID','Name','Text','Record Status','Date','Flag','N'])
    const book = new ExcelJS.Workbook()
    await book.xlsx.load(await writeViewXlsx(snapshot))
    assert.deepEqual(book.worksheets.map(s => s.name), ['Data'])
    const sheet = book.worksheets[0]
    assert.equal(sheet.rowCount, 3)
    assert.equal(sheet.columnCount, 7)
    assert.deepEqual(sheet.getRow(2).values.slice(1), ['0012','','=1+1','Old','02 Jan 2026',false,0])
    assert.equal(sheet.getCell('C2').formula, undefined)
    assert.equal(sheet.getCell('B3').value, 'Jane')
    sheet.eachRow(row => row.eachCell(cell => {
      const marked = markers && ['B2','D3'].includes(cell.address)
      assert.equal(cell.fill?.fgColor?.argb === 'FFFFFF00', marked)
      assert.equal(cell.font?.color?.argb === 'FFFF0000', marked)
      assert.equal(cell.note, undefined)
    }))
  })
}
test('reject overflow and sanitize file names', async () => {
  assert.equal(exportFilename('A/B.xlsx', new Date(2026,0,2)), 'A_B-2026-01-02.xlsx')
  await assert.rejects(writeViewXlsx({headers:['A'],rows:[[{value:'a'.repeat(32768)}]]}), /Excel/)
})
