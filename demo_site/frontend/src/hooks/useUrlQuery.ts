import { useCallback, useRef } from 'react'
import { useSearchParams } from 'react-router-dom'

export interface UrlQueryState {
  values: Record<string, string>
  setQuery: (
    patch: Record<string, string | number | undefined | null>,
    options?: { resetPage?: boolean },
  ) => void
}

export function useUrlQuery(defaults: Record<string, string>): UrlQueryState {
  const defaultsRef = useRef(defaults)
  const [searchParams, setSearchParams] = useSearchParams()

  const values: Record<string, string> = {}
  for (const key of Object.keys(defaultsRef.current)) {
    values[key] = searchParams.get(key) || defaultsRef.current[key]
  }

  const setQuery = useCallback(
    (
      patch: Record<string, string | number | undefined | null>,
      options: { resetPage?: boolean } = {},
    ) => {
      setSearchParams(
        (previous) => {
          const next = new URLSearchParams(previous)
          Object.entries(patch).forEach(([key, value]) => {
            if (value === undefined || value === null || value === '') {
              next.delete(key)
            } else {
              next.set(key, String(value))
            }
          })
          if (options.resetPage !== false && !('page' in patch)) {
            next.set('page', '1')
          }
          return next
        },
        { replace: true },
      )
    },
    [setSearchParams],
  )

  return { values, setQuery }
}

export function toPositiveInt(value: string | undefined, fallback: number): number {
  const parsed = Number(value)
  return Number.isInteger(parsed) && parsed > 0 ? parsed : fallback
}
