import type { PaginationProps } from 'antd'
import { MSG_TPL } from '../constants/messages'

interface PagerArgs {
  page: number
  pageSize: number
  total: number
  onChange: (page: number, pageSize: number) => void
  /** Prefix for anchors: `{testId}_item_{n}`, `{testId}_prev`, `{testId}_size_select`. */
  testId: string
}

/**
 * AntD pagination wired with stable anchors.
 *
 * Quick-jumper is intentionally disabled: AntD renders that input internally
 * with no way to attach a data-testid. Page numbers, prev/next and the page-size
 * selector are all addressable, and the page is in the URL so deep links work.
 */
export function pager({ page, pageSize, total, onChange, testId }: PagerArgs): PaginationProps {
  return {
    current: page,
    pageSize,
    total,
    showSizeChanger: { 'data-testid': `${testId}_size_select` } as never,
    showQuickJumper: false,
    showTotal: (count) => MSG_TPL.PAGER_TOTAL(count),
    onChange,
    itemRender: (_number, type, originalElement) => {
      const anchors: Record<string, string> = {
        prev: `${testId}_prev`,
        next: `${testId}_next`,
        'jump-prev': `${testId}_jump_prev`,
        'jump-next': `${testId}_jump_next`,
        page: `${testId}_item_${_number}`,
      }
      return <span data-testid={anchors[type] ?? `${testId}_item`}>{originalElement}</span>
    },
  }
}

/** Last page for a result set, or null when the current page is already valid. */
export function overflowPage(total: number, page: number, pageSize: number): number | null {
  if (total <= 0 || page <= 1) return null
  const lastPage = Math.max(1, Math.ceil(total / pageSize))
  return page > lastPage ? lastPage : null
}
