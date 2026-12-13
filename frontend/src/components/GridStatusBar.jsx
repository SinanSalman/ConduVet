import React from 'react'

/**
 * GridStatusBar — Community-tier replica of the AG Grid (Enterprise) status bar.
 *
 * Shows the total row count and switches to the filtered format
 * ("X of Y rows") when column filters are active — matching AG Grid's native
 * `agTotalAndFilteredRowCountComponent` behaviour and wording. Rendered by
 * DataEntry directly beneath the grid so it reads as part of the grid frame.
 *
 * Counts are refreshed by DataEntry via the grid's onFilterChanged /
 * onModelUpdated events and a rowData-sync effect.
 *
 * @param {number} total     - total rows loaded into the grid
 * @param {number} displayed - rows currently displayed after filtering
 */
export default function GridStatusBar({ total, displayed }) {
  const rowsLabel = n => (n === 1 ? 'row' : 'rows')
  const isFiltered = displayed < total

  return (
    <div
      className="shrink-0 flex items-center justify-end gap-1 h-7 px-3 bg-white border-x border-b border-gray-300 text-xs text-gray-700 select-none"
      title={isFiltered ? 'Rows displayed after filtering / total rows' : 'Total rows'}
    >
      {isFiltered && <span className="font-semibold">{displayed}</span>}
      {isFiltered && <span>of</span>}
      <span className="font-semibold">{total}</span>
      <span>{rowsLabel(total)}</span>
    </div>
  )
}