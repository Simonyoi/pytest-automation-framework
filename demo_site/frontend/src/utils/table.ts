import type { HTMLAttributes, TdHTMLAttributes } from 'react'

type CellProps = HTMLAttributes<HTMLTableCellElement> &
  TdHTMLAttributes<HTMLTableCellElement>

/**
 * Adds a stable column anchor to a table cell: `<td data-col="status">`.
 *
 * Row identity is already stable (`tr[data-row-key]` comes from AntD), but
 * without this a test asserting "the status cell of row 3" is forced back to
 * `td:nth-child(n)`.
 */
export function col(field: string) {
  return (): CellProps => ({ 'data-col': field } as unknown as CellProps)
}
