import { Button, Empty } from 'antd'
import { MSG } from '../constants/messages'

export function emptyNode(testId: string, description: string) {
  return (
    <span data-testid={testId}>
      <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={description} />
    </span>
  )
}

export function ErrorState({
  testId,
  text,
  onRetry,
}: {
  testId: string
  text: string
  onRetry: () => void
}) {
  return (
    <div className="page-error" role="alert" data-testid={testId} data-state="error">
      <span className="page-error-text">{text}</span>
      <Button size="small" onClick={onRetry} data-testid={`${testId}_retry`}>{MSG.RETRY}</Button>
    </div>
  )
}
