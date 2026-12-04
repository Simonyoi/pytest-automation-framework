import { LockOutlined, MailOutlined, UserOutlined } from '@ant-design/icons'
import { Button, Card, Form, Input, Typography } from 'antd'
import { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { apiPost, getErrorMessage } from '../api/client'
import { notify } from '../api/notify'
import { MSG } from '../constants/messages'
import { useSubmitGuard } from '../hooks/useSubmitGuard'
import { useAuthStore } from '../stores/auth'
import type { AuthData } from '../types'

interface RegisterForm {
  email: string
  nickname: string
  password: string
  confirm_password: string
}

export default function RegisterPage() {
  const [form] = Form.useForm<RegisterForm>()
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()
  const setAuth = useAuthStore((state) => state.setAuth)
  const accessToken = useAuthStore((state) => state.accessToken)
  const guard = useSubmitGuard()

  if (accessToken) {
    return <Navigate to="/dashboard" replace />
  }

  const handleFinish = async (values: RegisterForm) => {
    if (!guard()) return
    setLoading(true)
    try {
      const data = await apiPost<AuthData>('/auth/register', {
        email: values.email,
        nickname: values.nickname,
        password: values.password,
      })
      setAuth(data)
      notify.success(MSG.REGISTER_SUCCESS)
      navigate('/dashboard', { replace: true })
    } catch (error) {
      notify.error(getErrorMessage(error, MSG.REGISTER_FAILED))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page" data-page="register" data-loading={loading ? 'true' : 'false'}>
      <div className="auth-side">
        <div className="auth-brand">
          <UserOutlined />
          <span>{MSG.ADMIN_CONSOLE_2}</span>
        </div>
        <Typography.Title level={2} className="auth-side-title">{MSG.READONLY_2}<br />{MSG.TEXT_32}</Typography.Title>
        <Typography.Paragraph className="auth-side-desc">{MSG.REGISTER_ACCOUNT_READONLY_VIEWER_ADMIN_USER_MANAGEME}</Typography.Paragraph>
      </div>
      <div className="auth-panel">
        <Card className="auth-card auth-card-wide" bordered={false}>
          <Typography.Title level={3} data-testid="register_title">{MSG.ACCOUNT_3}</Typography.Title>
          <Typography.Paragraph type="secondary" className="auth-subtitle">{MSG.PASSWORD_AT_LEAST_8_CHARS_MUST_INCLUDE_LETTER_DIGIT}</Typography.Paragraph>
          <Form form={form} layout="vertical" requiredMark={false} onFinish={handleFinish}>
            <Form.Item
              name="nickname"
              label={MSG.NICKNAME}
              rules={[
                { required: true, message: MSG.INPUT_NICKNAME },
                { max: 30, message: MSG.NICKNAME_MAX_LENGTH_30_CHARS },
              ]}
            >
              <Input
                prefix={<UserOutlined />}
                placeholder={MSG.EXAMPLE_OPERATOR_SAMPLE}
                data-testid="register_nickname_input"
              />
            </Form.Item>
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
                placeholder="you@example.com"
                data-testid="register_email_input"
              />
            </Form.Item>
            <Form.Item
              name="password"
              label={MSG.PASSWORD}
              rules={[
                { required: true, message: MSG.INPUT_PASSWORD },
                { min: 8, message: MSG.PASSWORD_LENGTH_AT_LEAST_8_CHARS },
                {
                  pattern: /^(?=.*[A-Za-z])(?=.*\d).+$/,
                  message: MSG.PASSWORD_MUST_INCLUDE_LETTER_DIGIT,
                },
              ]}
            >
              <Input.Password
                prefix={<LockOutlined />}
                placeholder={MSG.AT_LEAST_8_CHARS_LETTER_DIGIT}
                data-testid="register_password_input"
              />
            </Form.Item>
            <Form.Item
              name="confirm_password"
              label={MSG.CONFIRM_PASSWORD}
              dependencies={['password']}
              rules={[
                { required: true, message: MSG.INPUT_AGAIN_PASSWORD },
                ({ getFieldValue }) => ({
                  validator(_, value) {
                    if (!value || getFieldValue('password') === value) {
                      return Promise.resolve()
                    }
                    return Promise.reject(new Error(MSG.TWICE_PASSWORD_MISMATCH))
                  },
                }),
              ]}
            >
              <Input.Password
                prefix={<LockOutlined />}
                placeholder={MSG.INPUT_AGAIN_PASSWORD}
                data-testid="register_confirm_password_input"
              />
            </Form.Item>
            <Button
              type="primary"
              htmlType="submit"
              block
              size="large"
              loading={loading}
              data-testid="register_submit_btn"
            >{MSG.REGISTER_AND_LOGIN}</Button>
          </Form>
          <div className="auth-switch">{MSG.ACCOUNT_4}<Link to="/login" data-testid="register_login_link">{MSG.BACK_TO_LOGIN}</Link>
          </div>
        </Card>
      </div>
    </div>
  )
}
