const systemFields = new Set(['owner', 'group', 'record_status', 'last_updated'])

export function snapshotView(api, index, showEdits) {
  const columns = api.getAllDisplayedColumns().flatMap(column => {
    const { field, headerName, valueFormatter } = column.getColDef()
    const schemaField = field?.startsWith('data.')
    if (!schemaField && !systemFields.has(field)) return []
    const historyKey = schemaField ? field.slice(5) : field === 'record_status' ? 'Record Status' : null
    return [{ column, headerName, historyKey, useFormatter: !!valueFormatter }]
  })
  if (!columns.length) throw new RangeError('No visible data columns to export.')
  const rows = []
  api.forEachNodeAfterFilterAndSort(rowNode => {
    if (!rowNode.data) return
    const edits = showEdits && index.get(String(rowNode.data.id))
    rows.push(columns.map(({ column, historyKey, useFormatter }) => {
      const raw = api.getCellValue({ rowNode, colKey: column, useFormatter })
      // Only primitives go to ExcelJS. Object values could describe formulas or links.
      const value = typeof raw === 'boolean' || typeof raw === 'number' ? raw : String(raw ?? '')
      return { value, highlighted: !!edits && edits.has(historyKey) }
    }))
  })
  return { headers: columns.map(c => c.headerName), rows }
}

export async function writeViewXlsx({ headers, rows }) {
  if (rows.length >= 1048576 || headers.length > 16384) {
    throw new RangeError('Too many rows or columns for Excel. Narrow the view and try again.')
  }
  const { default: ExcelJS } = await import('exceljs')
  const workbook = new ExcelJS.Workbook()
  const sheet = workbook.addWorksheet('Data', { views: [{ state: 'frozen', ySplit: 1 }] })
  const widths = headers.map(() => 12)
  function measure(value, i) {
    const length = String(value).length
    if (length > 32767) throw new RangeError('A cell exceeds the Excel limit of 32,767 characters.')
    widths[i] = Math.min(55, Math.max(widths[i], length + 3))
  }
  headers.forEach(measure)
  sheet.addRow(headers).font = { bold: true }
  const fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FFFFFF00' } }
  const font = { color: { argb: 'FFFF0000' } }
  for (const cells of rows) {
    const row = sheet.addRow([])
    cells.forEach(({ value, highlighted }, i) => {
      measure(value, i)
      const cell = row.getCell(i + 1)
      cell.value = value
      if (highlighted) {
        cell.fill = fill
        cell.font = font
      }
    })
  }
  widths.forEach((width, i) => { sheet.getColumn(i + 1).width = width })
  return workbook.xlsx.writeBuffer()
}

export function exportFilename(name, date = new Date()) {
  const safe = name.replace(/\.xlsx$/i, '').replace(/[\\/:*?"<>|\x00-\x1f]/g, '_').trim().slice(0, 120)
  const stamp = [date.getFullYear(), date.getMonth() + 1, date.getDate()]
    .map(n => String(n).padStart(2, '0')).join('-')
  return `${safe || 'ConduVet'}-${stamp}.xlsx`
}
