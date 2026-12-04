import {
  DeleteOutlined,
  EditOutlined,
  KeyOutlined,
  PlusOutlined,
  ReloadOutlined,
  SearchOutlined,
  StopOutlined,
  UserSwitchOutlined,
} from '@ant-design/icons'
import {
  Badge,
  Button,
  Card,
  Checkbox,
  Col,
  Form,
  Input,
  Modal,
  Row,
  Space,
  Table,
  Tag,
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { col } from '../utils/table'
import type { Key } from 'react'
import { useCallback, useEffect, useState } from 'react'
import { apiGet, apiPatch, apiPost, getErrorMessage } from '../api/client'
import { notify } from '../api/notify'
import Select from '../components/AppSelect'
import ConfirmButton from '../components/ConfirmButton'
import { ErrorState, emptyNode } from '../components/ListState'
import PageHeader from '../components/PageHeader'
import { overflowPage, pager } from '../components/pager'
import { MSG, MSG_TPL } from '../constants/messages'
import { useLatestRequest } from '../hooks/useLatestRequest'
import { useSubmitGuard } from '../hooks/useSubmitGuard'
import { toPositiveInt, useUrlQuery } from '../hooks/useUrlQuery'
import { useAuthStore } from '../stores/auth'
import type { Paginated, User, UserRole, UserStatus } from '../types'
import { ROLE_LABELS, USER_STATUS_LABELS } from '../types'
import { ROLE_COLORS, formatDateTime } from '../utils/format'

const QUERY_DEFAULTS = {
  page: '1',
  page_size: '10',
  q: '',
  role: '',
  status: '',
  sort_by: 'created_at',
  sort_order: 'desc',
}

interface UserFormValues {
  email: string
  nickname: string
  role: UserRole
  status: UserStatus
  password?: string
}

interface PasswordFormValues {
  new_password: string
}

export default function UsersPage() {
  const { values, setQuery } = useUrlQuery(QUERY_DEFAULTS)
  const currentUser = useAuthStore((state) => state.user)
  const [data, setData] = useState<Paginated<User>>({
    items: [],
    total: 0,
    page: 1,
    page_size: 10,
  })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [searchText, setSearchText] = useState(values.q)
  const [selectedIds, setSelectedIds] = useState<Key[]>([])
  const [actionLoading, setActionLoading] = useState<string | null>(null)
  const [batchLoading, setBatchLoading] = useState(false)
  const [modalMode, setModalMode] = useState<'create' | 'edit' | null>(null)
  const [editingUser, setEditingUser] = useState<User | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [resetTarget, setResetTarget] = useState<User | null>(null)
  const [resetSubmitting, setResetSubmitting] = useState(false)
  const [userForm] = Form.useForm<UserFormValues>()
  const [passwordForm] = Form.useForm<PasswordFormValues>()
  const submitGuard = useSubmitGuard()
  const { begin: beginRequest, isLatest } = useLatestRequest()

  const page = toPositiveInt(values.page, 1)
  const pageSize = toPositiveInt(values.page_size, 10)

  const pageUserIds = data.items.map((item) => item.id)
  const selectableIds = pageUserIds.filter((id) => id !== currentUser?.id)
  const allSelected =
    selectableIds.length > 0 && selectableIds.every((id) => selectedIds.includes(id))
  const partiallySelected =
    selectableIds.some((id) => selectedIds.includes(id)) && !allSelected

  useEffect(() => {
    setSearchText(values.q)
  }, [values.q])

  const fetchUsers = useCallback(
    async (withToast = false) => {
      const requestId = beginRequest()
      setLoading(true)
      setError(null)
      try {
        const params: Record<string, string | number> = {
          page,
          page_size: pageSize,
          sort_by: values.sort_by,
          sort_order: values.sort_order,
        }
        if (values.q) params.q = values.q
        if (values.role) params.role = values.role
        if (values.status) params.status = values.status
        const result = await apiGet<Paginated<User>>('/users', { params })
        if (!isLatest(requestId)) return
        setData(result)
        setSelectedIds((previous) =>
          previous.filter((id) => result.items.some((item) => item.id === id)),
        )
        const fallback = overflowPage(result.total, page, pageSize)
        if (fallback !== null) {
          notify.warning(MSG.PAGE_OUT_OF_RANGE)
          setQuery({ page: fallback })
          return
        }
        if (withToast) notify.success(MSG.LIST_REFRESH_SUCCESS)
      } catch (err) {
        if (!isLatest(requestId)) return
        const text = getErrorMessage(err, MSG.LIST_LOAD_FAILED)
        setError(text)
        notify.error(text)
      } finally {
        if (isLatest(requestId)) setLoading(false)
      }
    },
    [
      beginRequest,
      isLatest,
      page,
      pageSize,
      setQuery,
      values.q,
      values.role,
      values.status,
      values.sort_by,
      values.sort_order,
    ],
  )

  useEffect(() => {
    void fetchUsers()
  }, [fetchUsers])

  const openCreate = () => {
    setEditingUser(null)
    userForm.resetFields()
    userForm.setFieldsValue({ role: 'VIEWER', status: 'ACTIVE' })
    setModalMode('create')
  }

  const openEdit = (user: User) => {
    setEditingUser(user)
    userForm.resetFields()
    userForm.setFieldsValue({
      email: user.email,
      nickname: user.nickname,
      role: user.role,
      status: user.status,
    })
    setModalMode('edit')
  }

  const closeFormModal = () => {
    if (submitting) return
    setModalMode(null)
    setEditingUser(null)
    userForm.resetFields()
  }

  const submitUser = async () => {
    if (!submitGuard()) return
    try {
      const valuesToSubmit = await userForm.validateFields()
      setSubmitting(true)
      if (modalMode === 'create') {
        await apiPost<User>('/users', valuesToSubmit, { idempotent: true })
        notify.success(MSG.USER_CREATE_SUCCESS)
      } else if (editingUser) {
        const { password: _password, ...payload } = valuesToSubmit
        await apiPatch<User>(`/users/${editingUser.id}`, payload)
        notify.success(MSG.USER_UPDATE_SUCCESS)
      }
      setModalMode(null)
      setEditingUser(null)
      await fetchUsers()
    } catch (error) {
      if (error && typeof error === 'object' && 'errorFields' in error) {
        return
      }
      notify.error(getErrorMessage(error, MSG.OPERATION_FAILED))
    } finally {
      setSubmitting(false)
    }
  }

  const toggleStatus = async (user: User) => {
    const nextStatus: UserStatus = user.status === 'ACTIVE' ? 'DISABLED' : 'ACTIVE'
    setActionLoading(`status-${user.id}`)
    try {
      await apiPatch<User>(`/users/${user.id}/status`, { status: nextStatus })
      notify.success(MSG.USER_STATUS_SUCCESS)
      await fetchUsers()
    } catch (error) {
      notify.error(getErrorMessage(error, MSG.USER_STATUS_FAILED))
    } finally {
      setActionLoading(null)
    }
  }

  const submitResetPassword = async () => {
    if (!resetTarget) return
    try {
      const payload = await passwordForm.validateFields()
      setResetSubmitting(true)
      await apiPost(`/users/${resetTarget.id}/reset-password`, payload)
      notify.success(MSG.USER_RESET_SUCCESS)
      setResetTarget(null)
      passwordForm.resetFields()
    } catch (error) {
      if (error && typeof error === 'object' && 'errorFields' in error) {
        return
      }
      notify.error(getErrorMessage(error, MSG.USER_RESET_FAILED))
    } finally {
      setResetSubmitting(false)
    }
  }

  const batchDisable = async () => {
    if (selectedIds.length === 0) return
    setBatchLoading(true)
    try {
      await apiPost('/users/batch-disable', { ids: selectedIds }, { idempotent: true })
      notify.success(MSG.USER_BATCH_SUCCESS)
      setSelectedIds([])
      await fetchUsers()
    } catch (error) {
      notify.error(getErrorMessage(error, MSG.USER_BATCH_FAILED))
    } finally {
      setBatchLoading(false)
    }
  }

  const columns: ColumnsType<User> = [
    {
      title: MSG.EMAIL,
      dataIndex: 'email', onCell: col('email'),
      width: 220,
      render: (value: string) => <span className="mono">{value}</span>,
    },
    { title: MSG.NICKNAME, dataIndex: 'nickname', onCell: col('nickname'), width: 140 },
    {
      title: MSG.ROLE,
      dataIndex: 'role', onCell: col('role'),
      width: 110,
      render: (role: UserRole) => <Tag color={ROLE_COLORS[role]}>{ROLE_LABELS[role]}</Tag>,
    },
    {
      title: MSG.STATUS,
      dataIndex: 'status', onCell: col('status'),
      width: 110,
      render: (status: UserStatus) => (
        <Badge
          status={status === 'ACTIVE' ? 'success' : 'default'}
          text={USER_STATUS_LABELS[status]}
        />
      ),
    },
    {
      title: MSG.TEXT_28,
      dataIndex: 'created_at', onCell: col('created_at'),
      width: 180,
      render: (value: string) => formatDateTime(value),
    },
    {
      title: MSG.TEXT_7,
      key: 'actions',
      onCell: col('actions'),
      width: 240,
      fixed: 'right',
      render: (_, record) => (
        <Space size={4}>
          <Button
            type="link"
            size="small"
            icon={<EditOutlined />}
            data-testid={`user_edit_btn_${record.id}`}
            onClick={() => openEdit(record)}
          >{MSG.EDIT_2}</Button>
          <Button
            type="link"
            size="small"
            icon={<KeyOutlined />}
            data-testid={`user_reset_password_btn_${record.id}`}
            onClick={() => {
              passwordForm.resetFields()
              setResetTarget(record)
            }}
          >{MSG.RESET_PASSWORD}</Button>
          <ConfirmButton
            testId={`user_toggle_status_btn_${record.id}`}
            confirmTestId={`user_toggle_status_confirm_btn_${record.id}`}
            cancelTestId={`user_toggle_status_cancel_btn_${record.id}`}
            type="link"
            size="small"
            danger={record.status === 'ACTIVE'}
            disabled={record.id === currentUser?.id}
            loading={actionLoading === `status-${record.id}`}
            icon={record.status === 'ACTIVE' ? <StopOutlined /> : <UserSwitchOutlined />}
            title={record.status === 'ACTIVE' ? MSG.CONFIRM_DISABLE_USER : MSG.CONFIRM_ENABLE_USER}
            onConfirm={() => void toggleStatus(record)}
          >
            {record.status === 'ACTIVE' ? MSG.DISABLED : MSG.ENABLED}
          </ConfirmButton>
        </Space>
      ),
    },
  ]

  return (
    <div
      data-page="user-list"
      data-loading={loading ? 'true' : 'false'}
      data-total={data.total}
      data-error={error ? 'true' : 'false'}
    >
      <PageHeader
        title={MSG.USER_MANAGEMENT}
        subtitle={MSG.ADMIN_SEARCH_ROLE_STATUS_SORT_AND_BATCH_DISABLE}
        testId="user_title"
        extra={
          <Space>
            <Button
              icon={<ReloadOutlined />}
              loading={loading}
              data-testid="user_refresh_btn"
              onClick={() => void fetchUsers(true)}
            >{MSG.REFRESH}</Button>
            <Button
              type="primary"
              icon={<PlusOutlined />}
              data-testid="user_add_btn"
              onClick={openCreate}
            >{MSG.ADD_4}</Button>
          </Space>
        }
      />

      <Card className="filter-card">
        <div className="filter-row">
          <Input.Search
            allowClear
            placeholder={MSG.SEARCH_USER_HINT}
            value={searchText}
            onChange={(event) => setSearchText(event.target.value)}
            onSearch={(value) => setQuery({ q: value.trim() })}
            enterButton={<SearchOutlined />}
            style={{ width: 240 }}
            data-testid="user_search_input"
          />
          <Select
            allowClear
            placeholder={MSG.ROLE}
            value={values.role || undefined}
            options={Object.entries(ROLE_LABELS).map(([value, label]) => ({ value, label }))}
            onChange={(value) => setQuery({ role: value ?? '' })}
            style={{ width: 140 }}
            data-testid="user_role_filter"
          />
          <Select
            allowClear
            placeholder={MSG.STATUS}
            value={values.status || undefined}
            options={Object.entries(USER_STATUS_LABELS).map(([value, label]) => ({
              value,
              label,
            }))}
            onChange={(value) => setQuery({ status: value ?? '' })}
            style={{ width: 140 }}
            data-testid="user_status_filter"
          />
          <Select
            value={values.sort_by}
            options={[
              { value: 'created_at', label: MSG.TEXT_12 },
              { value: 'email', label: MSG.EMAIL_2 },
              { value: 'nickname', label: MSG.NICKNAME_2 },
              { value: 'role', label: MSG.ROLE_2 },
              { value: 'status', label: MSG.STATUS_2 },
            ]}
            onChange={(value) => setQuery({ sort_by: value })}
            style={{ width: 150 }}
            data-testid="user_sort_by_select"
          />
          <Select
            value={values.sort_order}
            options={[
              { value: 'desc', label: MSG.DESC },
              { value: 'asc', label: MSG.ASC },
            ]}
            onChange={(value) => setQuery({ sort_order: value })}
            style={{ width: 100 }}
            data-testid="user_sort_order_select"
          />
          <Button
            icon={<ReloadOutlined />}
            data-testid="user_reset_filter_btn"
            onClick={() => {
              setSearchText('')
              setQuery({
                q: '',
                role: '',
                status: '',
                sort_by: 'created_at',
                sort_order: 'desc',
                page: '1',
              })
            }}
          >{MSG.RESET}</Button>
          <ConfirmButton
            testId="user_batch_disable_btn"
            confirmTestId="user_batch_disable_confirm_btn"
            cancelTestId="user_batch_disable_cancel_btn"
            danger
            icon={<DeleteOutlined />}
            loading={batchLoading}
            disabled={selectedIds.length === 0}
            title={MSG_TPL.BATCH_DISABLE_CONFIRM(selectedIds.length)}
            onConfirm={() => void batchDisable()}
          >
            {MSG_TPL.BATCH_DISABLE_BUTTON(selectedIds.length)}
          </ConfirmButton>
        </div>
      </Card>

      {error ? (
        <ErrorState testId="user_error" text={error} onRetry={() => void fetchUsers()} />
      ) : null}

      <Card className="table-card">
        <div className="table-wrapper">
          
            <Table<User> data-testid="user_table"
              rowKey="id"
              loading={loading}
              columns={columns}
              dataSource={data.items}
              scroll={{ x: 980 }}
              locale={{ emptyText: emptyNode('user_empty', MSG.EMPTY_5) }}
              rowSelection={{
                selectedRowKeys: selectedIds,
                onChange: (keys) => setSelectedIds(keys),
                columnTitle: (
                  <Checkbox
                    data-testid="user_select_all_checkbox"
                    checked={allSelected}
                    indeterminate={partiallySelected}
                    disabled={selectableIds.length === 0}
                    onChange={(event) =>
                      setSelectedIds(event.target.checked ? selectableIds : [])
                    }
                  />
                ),
                getCheckboxProps: (record) =>
                  ({
                    disabled: record.id === currentUser?.id,
                    'data-testid': `user_row_checkbox_${record.id}`,
                  }) as never,
              }}
              pagination={pager({
                page,
                pageSize,
                total: data.total,
                testId: 'user_pager',
                onChange: (nextPage, nextSize) =>
                  setQuery({ page: nextPage, page_size: nextSize }),
              })}
            />
          
        </div>
      </Card>

      <Modal
        open={modalMode !== null}
        title={modalMode === 'create' ? MSG.ADD_4 : MSG.EDIT_4}
        onCancel={closeFormModal}
        forceRender
        maskClosable={false}
        footer={[
          <Button key="cancel" data-testid="user_cancel_btn" onClick={closeFormModal}>{MSG.CANCEL}</Button>,
          <Button
            key="submit"
            type="primary"
            loading={submitting}
            data-testid="user_submit_btn"
            onClick={() => void submitUser()}
          >{MSG.SAVE}</Button>,
        ]}
      >
        
          <Form data-testid="user_modal" data-state={modalMode !== null ? 'open' : 'closed'} form={userForm} layout="vertical" requiredMark={false}>
            <Form.Item
              name="email"
              label={MSG.EMAIL}
              rules={[
                { required: true, message: MSG.INPUT_EMAIL },
                { type: 'email', message: MSG.INPUT_VALID_EMAIL_FORMAT },
              ]}
            >
              <Input
                placeholder="user@example.com"
                disabled={modalMode === 'edit'}
                data-testid="user_email_input"
              />
            </Form.Item>
            <Form.Item
              name="nickname"
              label={MSG.NICKNAME}
              rules={[
                { required: true, message: MSG.INPUT_NICKNAME },
                { max: 30, message: MSG.NICKNAME_MAX_LENGTH_30_CHARS },
              ]}
            >
              <Input placeholder={MSG.OPERATOR_SAMPLE} data-testid="user_nickname_input" />
            </Form.Item>
            <Row gutter={12}>
              <Col span={12}>
                <Form.Item name="role" label={MSG.ROLE} rules={[{ required: true }]}>
                  <Select
                    options={Object.entries(ROLE_LABELS).map(([value, label]) => ({
                      value,
                      label,
                    }))}
                    data-testid="user_role_select"
                  />
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item name="status" label={MSG.STATUS} rules={[{ required: true }]}>
                  <Select
                    options={Object.entries(USER_STATUS_LABELS).map(([value, label]) => ({
                      value,
                      label,
                    }))}
                    data-testid="user_status_select"
                  />
                </Form.Item>
              </Col>
            </Row>
            {modalMode === 'create' && (
              <Form.Item
                name="password"
                label={MSG.INITIAL_PASSWORD}
                extra={MSG.AT_LEAST_8_CHARS_MUST_INCLUDE_LETTER_DIGIT}
                rules={[
                  { required: true, message: MSG.INPUT_INITIAL_PASSWORD },
                  { min: 8, message: MSG.PASSWORD_LENGTH_AT_LEAST_8_CHARS },
                  {
                    pattern: /^(?=.*[A-Za-z])(?=.*\d).+$/,
                    message: MSG.PASSWORD_MUST_INCLUDE_LETTER_DIGIT,
                  },
                ]}
              >
                <Input.Password
                  placeholder={MSG.EXAMPLE_USER12345}
                  data-testid="user_password_input"
                />
              </Form.Item>
            )}
          </Form>
        
      </Modal>

      <Modal
        open={resetTarget !== null}
        title={MSG_TPL.RESET_PASSWORD_TITLE(resetTarget?.nickname ?? '')}
        onCancel={() => {
          if (resetSubmitting) return
          setResetTarget(null)
          passwordForm.resetFields()
        }}
        maskClosable={false}
        forceRender
        footer={[
          <Button
            key="cancel"
            data-testid="user_reset_cancel_btn"
            onClick={() => {
              setResetTarget(null)
              passwordForm.resetFields()
            }}
          >{MSG.CANCEL}</Button>,
          <Button
            key="submit"
            type="primary"
            loading={resetSubmitting}
            data-testid="user_reset_submit_btn"
            onClick={() => void submitResetPassword()}
          >{MSG.RESET}</Button>,
        ]}
      >
        
          <Form data-testid="user_reset_modal" data-state={resetTarget ? 'open' : 'closed'} form={passwordForm} layout="vertical" requiredMark={false}>
            <Form.Item
              name="new_password"
              label={MSG.NEW_PASSWORD}
              rules={[
                { required: true, message: MSG.INPUT_NEW_PASSWORD },
                { min: 8, message: MSG.PASSWORD_LENGTH_AT_LEAST_8_CHARS },
                {
                  pattern: /^(?=.*[A-Za-z])(?=.*\d).+$/,
                  message: MSG.PASSWORD_MUST_INCLUDE_LETTER_DIGIT,
                },
              ]}
            >
              <Input.Password
                placeholder={MSG.AT_LEAST_8_CHARS_LETTER_DIGIT}
                data-testid="user_reset_password_input"
              />
            </Form.Item>
          </Form>
        
      </Modal>
    </div>
  )
}
