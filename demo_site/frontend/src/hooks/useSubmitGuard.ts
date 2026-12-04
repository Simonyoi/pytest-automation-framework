import { useCallback, useRef } from 'react'
import { notify } from '../api/notify'
import { MSG } from '../constants/messages'

/**
 * Client-side duplicate-submit guard in addition to the loading button state.
 * The backend still enforces an Idempotency-Key for every create request.
 *
 * A duplicate click within 2 seconds is rejected by the client guard; the
 * backend Idempotency-Key check returns 409 for a replayed request.
 *
 * A blocked click is no longer silent: it surfaces a warning toast so the UI
 * (and an automated test) can observe that the click was intentionally ignored.
 */
export function useSubmitGuard(cooldownMs = 2000): () => boolean {
  const lastSubmitRef = useRef(0)
  return useCallback(() => {
    const now = Date.now()
    if (now - lastSubmitRef.current < cooldownMs) {
      notify.warning(MSG.SUBMIT_TOO_FAST)
      return false
    }
    lastSubmitRef.current = now
    return true
  }, [cooldownMs])
}
