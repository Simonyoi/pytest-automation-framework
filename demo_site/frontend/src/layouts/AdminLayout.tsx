import {
  ApartmentOutlined,
  AppstoreOutlined,
  DashboardOutlined,
  LogoutOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  ShoppingCartOutlined,
  TagOutlined,
  TeamOutlined,
  UserOutlined,
} from '@ant-design/icons'
import { Avatar, Button, Layout, Menu, Space, Tag, Typography } from 'antd'
import type { MenuProps } from 'antd'
import { useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { apiPost } from '../api/client'
import { notify } from '../api/notify'
import { MSG } from '../constants/messages'
import { useAuthStore } from '../stores/auth'
import { ROLE_LABELS } from '../types'
import { ROLE_COLORS } from '../utils/format'

const { Header, Sider, Content } = Layout

export default function AdminLayout() {
  const [collapsed, setCollapsed] = useState(false)
  const [loggingOut, setLoggingOut] = useState(false)
  const navigate = useNavigate()
  const location = useLocation()
  const user = useAuthStore((state) => state.user)
  const refreshToken = useAuthStore((state) => state.refreshToken)
  const clearAuth = useAuthStore((state) => state.clearAuth)

  const items: MenuProps['items'] = [
    {
      key: '/dashboard',
      icon: <DashboardOutlined />,
      label: <span data-testid="nav_dashboard">{MSG.DASHBOARD}</span>,
    },
    ...(user?.role === 'ADMIN'
      ? [
          {
            key: '/users',
            icon: <TeamOutlined />,
            label: <span data-testid="nav_users">{MSG.USER_MANAGEMENT}</span>,
          },
        ]
      : []),
    {
      key: '/products',
      icon: <AppstoreOutlined />,
      label: <span data-testid="nav_products">{MSG.PRODUCT_MANAGEMENT}</span>,
    },
    {
      key: '/categories',
      icon: <ApartmentOutlined />,
      label: <span data-testid="nav_categories">{MSG.CATEGORY_MANAGEMENT}</span>,
    },
    {
      key: '/orders',
      icon: <ShoppingCartOutlined />,
      label: <span data-testid="nav_orders">{MSG.ORDER_MANAGEMENT}</span>,
    },
    {
      key: '/coupons',
      icon: <TagOutlined />,
      label: <span data-testid="nav_coupons">{MSG.COUPON}</span>,
    },
  ]

  const handleLogout = async () => {
    setLoggingOut(true)
    try {
      await apiPost('/auth/logout', { refresh_token: refreshToken })
      notify.success(MSG.LOGOUT_SUCCESS)
    } catch {
      // A local logout must always succeed even when the token already expired.
      notify.warning(MSG.LOGOUT_FAILED)
    } finally {
      clearAuth()
      setLoggingOut(false)
      navigate('/login', { replace: true })
    }
  }

  return (
    <Layout className="app-layout">
      <Sider
        width={228}
        collapsible
        collapsed={collapsed}
        trigger={null}
        className="app-sider"
      >
        <div className="brand">
          <ShoppingCartOutlined className="brand-icon" />
          {!collapsed && (
            <div>
              <div className="brand-title">{MSG.CONSOLE_BRAND}</div>
              <div className="brand-subtitle">OPS CONSOLE</div>
            </div>
          )}
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[location.pathname]}
          items={items}
          onClick={({ key }) => navigate(key)}
          className="app-menu"
        />
      </Sider>
      <Layout>
        <Header className="app-header">
          <Space size={12}>
            <Button
              type="text"
              aria-label={MSG.TOGGLE_SIDEBAR}
              data-testid="layout_collapse_btn"
              icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
              onClick={() => setCollapsed((value) => !value)}
            />
            <Typography.Text type="secondary" data-testid="layout_current_path">
              {location.pathname}
            </Typography.Text>
          </Space>
          <Space size={16}>
            <Space size={8}>
              <Avatar icon={<UserOutlined />} style={{ backgroundColor: '#1677ff' }} />
              <span data-testid="layout_user_nickname">{user?.nickname ?? '-'}</span>
              {user && (
                <Tag color={ROLE_COLORS[user.role]} data-testid="layout_user_role">
                  {ROLE_LABELS[user.role]}
                </Tag>
              )}
            </Space>
            <Button
              icon={<LogoutOutlined />}
              loading={loggingOut}
              data-testid="layout_logout_btn"
              onClick={handleLogout}
            >{MSG.TEXT_4}</Button>
          </Space>
        </Header>
        <Content className="app-content">
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  )
}
