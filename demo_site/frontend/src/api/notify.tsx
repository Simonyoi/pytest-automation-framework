import { message } from 'antd'

/**
 * Single entry point for all user-facing toast feedback.
 *
 * Every toast renders a stable anchor so Playwright never has to match on
 * Chinese copy alone:
 *
 *   <span data-testid="toast" data-type="success" data-text="...">...</span>
 */
export type ToastKind = 'success' | 'error' | 'warning' | 'info'

const DEFAULT_DURATION = 5

// One portal target for every toast, and a duration long enough for a UI
// assertion to observe it. `getContainer` is a function, so it is safe to call
// before the container mounts (falls back to body).
message.config({
  duration: DEFAULT_DURATION,
  getContainer: () => document.getElementById('toast-container') ?? document.body,
})

function open(kind: ToastKind, text: string, duration: number): void {
  message.open({
    type: kind,
    duration,
    className: 'app-toast',
    content: (
      <span data-testid="toast" data-type={kind} data-text={text}>
        {text}
      </span>
    ),
  })
}

export const notify = {
  success: (text: string, duration = DEFAULT_DURATION) => open('success', text, duration),
  error: (text: string, duration = DEFAULT_DURATION) => open('error', text, duration),
  warning: (text: string, duration = DEFAULT_DURATION) => open('warning', text, duration),
  info: (text: string, duration = DEFAULT_DURATION) => open('info', text, duration),
}
