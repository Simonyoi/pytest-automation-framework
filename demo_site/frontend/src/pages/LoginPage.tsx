import { LockOutlined, MailOutlined, ShoppingCartOutlined } from '@ant-design/icons'
import { Button, Card, Form, Input, Typography } from 'antd'
import { useState } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { apiPost, getErrorMessage } from '../api/client'
import { notify } from '../api/notify'
import { DEMO_ACCOUNTS } from '../constants/demoAccounts'
import { MSG } from '../constants/messages'
import { useSubmitGuard } from '../hooks/useSubmitGuard'
import { useAuthStore } from '../stores/auth'
import type { AuthData } from '../types'

interface LoginForm {
  email: string
  password: string
}

function safeRedirect(value: string | null): string {
  if (value && value.startsWith('/') && !value.startsWith('//')) {
    return value
  }
  return '/dashboard'
}

export default function LoginPage() {
  const [form] = Form.useForm<LoginForm>()
  const [loading, setLoading] = useState(false)
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const setAuth = useAuthStore((state) => state.setAuth)
  const accessToken = useAuthStore((state) => state.accessToken)
  const guard = useSubmitGuard()

  if (accessToken) {
    return <Navigate to={safeRedirect(searchParams.get('redirect'))} replace />
  }

  const handleFinish = async (values: LoginForm) => {
    if (!guard()) return
    setLoading(true)
    try {
      const data = await apiPost<AuthData>('/auth/login', values)
      setAuth(data)
      notify.success(MSG.LOGIN_SUCCESS)
      navigate(safeRedirect(searchParams.get('redirect')), { replace: true })
    } catch (error) {
      notify.error(getErrorMessage(error, MSG.LOGIN_FAILED))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page" data-page="login" data-loading={loading ? 'true' : 'false'}>
      <div className="auth-side">
        <div className="auth-brand">
          <ShoppingCartOutlined />
          <span>{MSG.ADMIN_CONSOLE}</span>
        </div>
        <Typography.Title level={2} className="auth-side-title">{MSG.TEXT_16}<br />{MSG.TEXT_17}</Typography.Title>
        <Typography.Paragraph className="auth-side-desc">{MSG.COUPON_AND_STOCK_AND_ROLE}</Typography.Paragraph>
      </div>
      <div className="auth-panel">
        <Card className="auth-card" bordered={false}>
          <Typography.Title level={3} data-testid="login_title">{MSG.LOGIN}</Typography.Title>
          <Typography.Paragraph type="secondary" className="auth-subtitle">{MSG.ACCOUNT}</Typography.Paragraph>
          <Form
            form={form}
            layout="vertical"
            requiredMark={false}
            initialValues={{ email: '', password: '' }}
            onFinish={handleFinish}
          >
            <Form.Item
              name="email"
              label={MSG.EMAIL}
              rules={[
                { required: true, message: MSG.INPUT_EMAIL },
                { type: 'email', message: MSG.INPUT_VALID_EMAIL_FORMAT },
              ]}
            >
              <Input
                prefix={<MailOutlined />}
                placeholder={DEMO_ACCOUNTS[0].email}
                autoComplete="email"
                data-testid="login_email_input"
              />
            </Form.Item>
            <Form.Item
              name="password"
              label={MSG.PASSWORD}
              rules={[{ required: true, message: MSG.INPUT_PASSWORD }]}
            >
              <Input.Password
                prefix={<LockOutlined />}
                placeholder={MSG.INPUT_PASSWORD}
                autoComplete="current-password"
                data-testid="login_password_input"
              />
            </Form.Item>
            <Button
              type="primary"
              htmlType="submit"
              block
              size="large"
              loading={loading}
              data-testid="login_submit_btn"
            >{MSG.LOGIN}</Button>
          </Form>
          <div className="auth-switch">{MSG.ACCOUNT_2}<Link to="/register" data-testid="login_register_link">{MSG.REGISTER_NOW}</Link>
          </div>
          <div className="demo-accounts" data-testid="login_demo_accounts">
            <Typography.Text type="secondary">{MSG.DEMO_ACCOUNTS}</Typography.Text>
            {DEMO_ACCOUNTS.map((account) => (
              <span key={account.email}>
                {account.email} / {account.password}
              </span>
            ))}
          </div>
        </Card>
      </div>
    </div>
  )
}
