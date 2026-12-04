import { Button, Result } from 'antd'
import type { ReactNode } from 'react'
import { Navigate, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { MSG } from '../constants/messages'
import { useAuthStore } from '../stores/auth'
import type { UserRole } from '../types'

export function RequireAuth() {
  const accessToken = useAuthStore((state) => state.accessToken)
  const location = useLocation()
  if (!accessToken) {
    const redirect = encodeURIComponent(`${location.pathname}${location.search}`)
    return <Navigate to={`/login?redirect=${redirect}`} replace />
  }
  return <Outlet />
}

export function RequireRole({
  roles,
  children,
}: {
  roles: UserRole[]
  children: ReactNode
}) {
  const user = useAuthStore((state) => state.user)
  const navigate = useNavigate()
  if (!user || !roles.includes(user.role)) {
    return (
      <div className="standalone-result" data-page="forbidden">
        <Result
          status="403"
          title="403"
          subTitle={MSG.FORBIDDEN}
          extra={
            <Button
              type="primary"
              data-testid="forbidden_back_btn"
              onClick={() => navigate('/dashboard', { replace: true })}
            >{MSG.TEXT_18}</Button>
          }
        />
      </div>
    )
  }
  return <>{children}</>
}
