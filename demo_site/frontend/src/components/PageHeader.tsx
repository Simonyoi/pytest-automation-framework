import type { ReactNode } from 'react'
import { Space, Typography } from 'antd'

export default function PageHeader({
  title,
  subtitle,
  testId,
  extra,
}: {
  title: string
  subtitle?: string
  testId?: string
  extra?: ReactNode
}) {
  return (
    <div className="page-header">
      <div>
        <Typography.Title level={4} className="page-title" data-testid={testId}>
          {title}
        </Typography.Title>
        {subtitle && (
          <Typography.Text type="secondary" className="page-subtitle">
            {subtitle}
          </Typography.Text>
        )}
      </div>
      {extra && <Space wrap>{extra}</Space>}
    </div>
  )
}
