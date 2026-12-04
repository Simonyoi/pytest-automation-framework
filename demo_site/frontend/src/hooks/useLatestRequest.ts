import { useCallback, useRef } from 'react'

/**
 * Guards list requests against out-of-order responses.
 *
 * Filter changes fire requests quickly; without this a slower earlier response
 * can overwrite the newer one, leaving the table showing data that does not
 * match the active filters (a classic flaky-test source).
 */
export function useLatestRequest() {
  const sequence = useRef(0)

  const begin = useCallback(() => {
    sequence.current += 1
    return sequence.current
  }, [])

  const isLatest = useCallback((id: number) => id === sequence.current, [])

  return { begin, isLatest }
}
