import {
  DeleteOutlined,
  EditOutlined,
  PlusOutlined,
  ReloadOutlined,
  SearchOutlined,
} from '@ant-design/icons'
import {
  Button,
  Card,
  DatePicker,
  Form,
  Input,
  InputNumber,
  Modal,
  Row,
  Col,
  Space,
  Switch,
  Table,
  Tag,
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { col } from '../utils/table'
import dayjs, { type Dayjs } from 'dayjs'
import { useCallback, useEffect, useState } from 'react'
import {
  apiDelete,
  apiGet,
  apiPatch,
  apiPost,
  getErrorMessage,
} from '../api/client'
import { notify } from '../api/notify'
import Select from '../components/AppSelect'
import ConfirmButton from '../components/ConfirmButton'
import { ErrorState, emptyNode } from '../components/ListState'
import PageHeader from '../components/PageHeader'
import { overflowPage, pager } from '../components/pager'
import { MSG } from '../constants/messages'
import { useLatestRequest } from '../hooks/useLatestRequest'
import { useSubmitGuard } from '../hooks/useSubmitGuard'
import { toPositiveInt, useUrlQuery } from '../hooks/useUrlQuery'
import { useAuthStore } from '../stores/auth'
import type { Coupon, CouponType, Paginated } from '../types'
import { COUPON_TYPE_LABELS } from '../types'
import {
  centsToYuan,
  couponValueText,
  formatCurrency,
  formatDateTime,
  yuanToCents,
} from '../utils/format'

const QUERY_DEFAULTS = {
  page: '1',
  page_size: '10',
  q: '',
  type: '',
  enabled: '',
  sort_by: 'created_at',
  sort_order: 'desc',
}

interface CouponFormValues {
  code: string
  type: CouponType
  threshold_yuan: number
  value_input: number
  expire_at: Dayjs
  enabled: boolean
}

export default function CouponsPage() {
  const { values, setQuery } = useUrlQuery(QUERY_DEFAULTS)
  const role = useAuthStore((state) => state.user?.role)
  const canWrite = role === 'ADMIN' || role === 'OPERATOR'
  const [data, setData] = useState<Paginated<Coupon>>({
    items: [],
    total: 0,
    page: 1,
    page_size: 10,
  })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [searchText, setSearchText] = useState(values.q)
  const [modalOpen, setModalOpen] = useState(false)
  const [editingCoupon, setEditingCoupon] = useState<Coupon | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [actionLoading, setActionLoading] = useState<string | null>(null)
  const [form] = Form.useForm<CouponFormValues>()
  const couponType = Form.useWatch('type', form)
  const submitGuard = useSubmitGuard()
  const { begin: beginRequest, isLatest } = useLatestRequest()

  const page = toPositiveInt(values.page, 1)
  const pageSize = toPositiveInt(values.page_size, 10)

  useEffect(() => {
    setSearchText(values.q)
  }, [values.q])

  const fetchCoupons = useCallback(
    async (withToast = false) => {
      const requestId = beginRequest()
      setLoading(true)
      setError(null)
      try {
        const params: Record<string, string | number | boolean> = {
          page,
          page_size: pageSize,
          sort_by: values.sort_by,
          sort_order: values.sort_order,
        }
        if (values.q) params.q = values.q
        if (values.type) params.type = values.type
        if (values.enabled) params.enabled = values.enabled === 'true'
        const result = await apiGet<Paginated<Coupon>>('/coupons', { params })
        if (!isLatest(requestId)) return
        setData(result)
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
      values.enabled,
      values.q,
      values.sort_by,
      values.sort_order,
      values.type,
    ],
  )

  useEffect(() => {
    void fetchCoupons()
  }, [fetchCoupons])

  const openCreate = () => {
    setEditingCoupon(null)
    form.resetFields()
    form.setFieldsValue({
      type: 'FULL_REDUCTION',
      threshold_yuan: 100,
      value_input: 10,
      enabled: true,
      expire_at: dayjs().add(30, 'day'),
    })
    setModalOpen(true)
  }

  const openEdit = (coupon: Coupon) => {
    setEditingCoupon(coupon)
    form.resetFields()
    form.setFieldsValue({
      code: coupon.code,
      type: coupon.type,
      threshold_yuan: centsToYuan(coupon.threshold),
      value_input: coupon.type === 'DISCOUNT' ? coupon.value : centsToYuan(coupon.value),
      expire_at: dayjs(coupon.expire_at),
      enabled: coupon.enabled,
    })
    setModalOpen(true)
  }

  const closeModal = () => {
    if (submitting) return
    setModalOpen(false)
    setEditingCoupon(null)
    form.resetFields()
  }

  const submitCoupon = async () => {
    if (!submitGuard()) return
    try {
      const valuesToSubmit = await form.validateFields()
      const threshold = yuanToCents(valuesToSubmit.threshold_yuan ?? 0)
      const value =
        valuesToSubmit.type === 'DISCOUNT'
          ? Math.round(valuesToSubmit.value_input)
          : yuanToCents(valuesToSubmit.value_input)
      if (valuesToSubmit.type === 'DISCOUNT' && (value < 1 || value > 99)) {
        notify.error(MSG.COUPON_DISCOUNT_INVALID)
        return
      }
      if (valuesToSubmit.type === 'FULL_REDUCTION' && value >= threshold) {
        notify.error(MSG.COUPON_REDUCTION_INVALID)
        return
      }
      const payload = {
        code: valuesToSubmit.code.trim().toUpperCase(),
        type: valuesToSubmit.type,
        threshold,
        value,
        expire_at: valuesToSubmit.expire_at.toISOString(),
        enabled: valuesToSubmit.enabled,
      }
      setSubmitting(true)
      if (editingCoupon) {
        await apiPatch<Coupon>(`/coupons/${editingCoupon.id}`, payload)
        notify.success(MSG.COUPON_UPDATE_SUCCESS)
      } else {
        await apiPost<Coupon>('/coupons', payload, { idempotent: true })
        notify.success(MSG.COUPON_CREATE_SUCCESS)
      }
      setModalOpen(false)
      setEditingCoupon(null)
      await fetchCoupons()
    } catch (error) {
      if (error && typeof error === 'object' && 'errorFields' in error) {
        return
      }
      notify.error(getErrorMessage(error, MSG.OPERATION_FAILED))
    } finally {
      setSubmitting(false)
    }
  }

  const toggleCoupon = async (coupon: Coupon, enabled: boolean) => {
    setActionLoading(`status-${coupon.id}`)
    try {
      await apiPatch<Coupon>(`/coupons/${coupon.id}/status`, { enabled })
      notify.success(MSG.COUPON_STATUS_SUCCESS)
      await fetchCoupons()
    } catch (error) {
      notify.error(getErrorMessage(error, MSG.COUPON_STATUS_FAILED))
    } finally {
      setActionLoading(null)
    }
  }

  const deleteCoupon = async (coupon: Coupon) => {
    setActionLoading(`delete-${coupon.id}`)
    try {
      await apiDelete(`/coupons/${coupon.id}`)
      notify.success(MSG.COUPON_DELETE_SUCCESS)
      await fetchCoupons()
    } catch (error) {
      notify.error(getErrorMessage(error, MSG.COUPON_DELETE_FAILED))
    } finally {
      setActionLoading(null)
    }
  }

  const columns: ColumnsType<Coupon> = [
    {
      title: MSG.CODE,
      dataIndex: 'code', onCell: col('code'),
      width: 150,
      render: (value: string) => <span className="mono">{value}</span>,
    },
    {
      title: MSG.TYPE,
      dataIndex: 'type', onCell: col('type'),
      width: 110,
      render: (type: CouponType) => (
        <Tag color={type === 'DISCOUNT' ? 'purple' : 'blue'}>{COUPON_TYPE_LABELS[type]}</Tag>
      ),
    },
    {
      title: MSG.TEXT_10,
      key: 'value',
      onCell: col('value'),
      width: 230,
      render: (_, record) => couponValueText(record),
    },
    {
      title: MSG.TEXT_11,
      dataIndex: 'threshold', onCell: col('threshold'),
      width: 130,
      render: (value: number) => (value === 0 ? MSG.NO_THRESHOLD : formatCurrency(value)),
    },
    {
      title: MSG.EXPIRE_TIME,
      dataIndex: 'expire_at', onCell: col('expire_at'),
      width: 190,
      render: (value: string, record) => (
        <Space size={4}>
          <span>{formatDateTime(value)}</span>
          {record.is_expired ? (
            <Tag color="red" data-expired="true">
              {MSG.EXPIRED}
            </Tag>
          ) : null}
          {!record.usable && !record.is_expired ? <Tag>{MSG.COUPON_DISABLED}</Tag> : null}
        </Space>
      ),
    },
    {
      title: MSG.ENABLED,
      dataIndex: 'enabled', onCell: col('enabled'),
      width: 100,
      render: (enabled: boolean, record) => (
        <Switch
          checked={enabled}
          checkedChildren={MSG.ENABLED}
          unCheckedChildren={MSG.COUPON_DISABLED}
          loading={actionLoading === `status-${record.id}`}
          disabled={!canWrite}
          data-testid={`coupon_status_switch_${record.id}`}
          onChange={(checked) => void toggleCoupon(record, checked)}
        />
      ),
    },
    {
      title: MSG.TEXT_7,
      key: 'actions',
      onCell: col('actions'),
      width: 150,
      fixed: 'right',
      render: (_, record) =>
        canWrite ? (
          <Space size={4}>
            <Button
              type="link"
              size="small"
              icon={<EditOutlined />}
              data-testid={`coupon_edit_btn_${record.id}`}
              onClick={() => openEdit(record)}
            >{MSG.EDIT_2}</Button>
            <ConfirmButton
              testId={`coupon_delete_btn_${record.id}`}
              confirmTestId={`coupon_delete_confirm_btn_${record.id}`}
              cancelTestId={`coupon_delete_cancel_btn_${record.id}`}
              type="link"
              size="small"
              danger
              icon={<DeleteOutlined />}
              loading={actionLoading === `delete-${record.id}`}
              title={MSG.CONFIRM_DELETE_COUPON}
              okText={MSG.DELETE}
              onConfirm={() => void deleteCoupon(record)}
            >{MSG.DELETE}</ConfirmButton>
          </Space>
        ) : (
          <span className="muted">{MSG.READONLY}</span>
        ),
    },
  ]

  return (
    <div
      data-page="coupon-list"
      data-loading={loading ? 'true' : 'false'}
      data-total={data.total}
      data-error={error ? 'true' : 'false'}
    >
      <PageHeader
        title={MSG.COUPON}
        subtitle={MSG.FULL_REDUCTION_AND_DISCOUNT_CRUD_CODE}
        testId="coupon_title"
        extra={
          <Space>
            <Button
              icon={<ReloadOutlined />}
              loading={loading}
              data-testid="coupon_refresh_btn"
              onClick={() => void fetchCoupons(true)}
            >{MSG.REFRESH}</Button>
            {canWrite ? (
              <Button
                type="primary"
                icon={<PlusOutlined />}
                data-testid="coupon_add_btn"
                onClick={openCreate}
              >{MSG.ADD_COUPON}</Button>
            ) : null}
          </Space>
        }
      />

      <Card className="filter-card">
        <div className="filter-row">
          <Input.Search
            allowClear
            placeholder={MSG.SEARCH_COUPON_HINT}
            value={searchText}
            onChange={(event) => setSearchText(event.target.value)}
            onSearch={(value) => setQuery({ q: value.trim() })}
            enterButton={<SearchOutlined />}
            style={{ width: 240 }}
            data-testid="coupon_search_input"
          />
          <Select
            allowClear
            placeholder={MSG.TYPE}
            value={values.type || undefined}
            options={Object.entries(COUPON_TYPE_LABELS).map(([value, label]) => ({
              value,
              label,
            }))}
            onChange={(value) => setQuery({ type: value ?? '' })}
            style={{ width: 140 }}
            data-testid="coupon_type_filter"
          />
          <Select
            allowClear
            placeholder={MSG.ENABLED_STATUS}
            value={values.enabled || undefined}
            options={[
              { value: 'true', label: MSG.ENABLED },
              { value: 'false', label: MSG.COUPON_DISABLED },
            ]}
            onChange={(value) => setQuery({ enabled: value ?? '' })}
            style={{ width: 140 }}
            data-testid="coupon_enabled_filter"
          />
          <Select
            value={values.sort_by}
            options={[
              { value: 'created_at', label: MSG.TEXT_12 },
              { value: 'expire_at', label: MSG.EXPIRE_TIME_3 },
              { value: 'code', label: MSG.CODE_2 },
              { value: 'value', label: MSG.TEXT_13 },
            ]}
            onChange={(value) => setQuery({ sort_by: value })}
            style={{ width: 140 }}
            data-testid="coupon_sort_by_select"
          />
          <Select
            value={values.sort_order}
            options={[
              { value: 'desc', label: MSG.DESC },
              { value: 'asc', label: MSG.ASC },
            ]}
            onChange={(value) => setQuery({ sort_order: value })}
            style={{ width: 120 }}
            data-testid="coupon_sort_select"
          />
          <Button
            icon={<ReloadOutlined />}
            data-testid="coupon_reset_filter_btn"
            onClick={() => {
              setSearchText('')
              setQuery({
                q: '',
                type: '',
                enabled: '',
                sort_by: 'created_at',
                sort_order: 'desc',
                page: '1',
              })
            }}
          >{MSG.RESET}</Button>
        </div>
      </Card>

      {error ? (
        <ErrorState testId="coupon_error" text={error} onRetry={() => void fetchCoupons()} />
      ) : null}

      <Card className="table-card">
        <div className="table-wrapper">
          
            <Table<Coupon> data-testid="coupon_table"
              rowKey="id"
              loading={loading}
              columns={columns}
              dataSource={data.items}
              scroll={{ x: 1000 }}
              locale={{ emptyText: emptyNode('coupon_empty', MSG.EMPTY_COUPON) }}
              pagination={pager({
                page,
                pageSize,
                total: data.total,
                testId: 'coupon_pager',
                onChange: (nextPage, nextSize) =>
                  setQuery({ page: nextPage, page_size: nextSize }),
              })}
            />
          
        </div>
      </Card>

      <Modal
        open={modalOpen}
        title={editingCoupon ? MSG.EDIT_COUPON : MSG.ADD_COUPON}
        onCancel={closeModal}
        width={640}
        maskClosable={false}
        forceRender
        footer={[
          <Button key="cancel" data-testid="coupon_cancel_btn" onClick={closeModal}>{MSG.CANCEL}</Button>,
          <Button
            key="submit"
            type="primary"
            loading={submitting}
            data-testid="coupon_submit_btn"
            onClick={() => void submitCoupon()}
          >{MSG.SAVE}</Button>,
        ]}
      >
        
          <Form data-testid="coupon_modal" data-state={modalOpen ? 'open' : 'closed'} form={form} layout="vertical" requiredMark={false}>
            <Row gutter={16}>
              <Col span={12}>
                <Form.Item
                  name="code"
                  label={MSG.COUPON_CODE}
                  rules={[
                    { required: true, message: MSG.INPUT_CODE },
                    {
                      pattern: /^[A-Za-z0-9_-]{3,32}$/,
                      message: MSG.CODE_INCLUDE_LETTER_DIGIT_OR_3_32,
                    },
                  ]}
                >
                  <Input
                    placeholder="WELCOME10"
                    style={{ textTransform: 'uppercase' }}
                    data-testid="coupon_code_input"
                  />
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item name="type" label={MSG.TYPE} rules={[{ required: true }]}>
                  <Select
                    options={Object.entries(COUPON_TYPE_LABELS).map(([value, label]) => ({
                      value,
                      label,
                    }))}
                    data-testid="coupon_type_select"
                  />
                </Form.Item>
              </Col>
            </Row>
            <Row gutter={16}>
              <Col span={12}>
                <Form.Item
                  name="threshold_yuan"
                  label={MSG.TEXT_9}
                  rules={[{ required: true, message: MSG.INPUT_THRESHOLD_AMOUNT }]}
                >
                  <InputNumber
                    min={0}
                    precision={2}
                    style={{ width: '100%' }}
                    prefix="¥"
                    data-testid="coupon_threshold_input"
                  />
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item
                  name="value_input"
                  label={
                    couponType === 'DISCOUNT' ? MSG.DISCOUNT_1_99_90 : MSG.TEXT_14
                  }
                  rules={[
                    { required: true, message: MSG.INPUT_COUPON_VALUE },
                    {
                      type: 'number',
                      min: couponType === 'DISCOUNT' ? 1 : 0.01,
                      max: couponType === 'DISCOUNT' ? 99 : undefined,
                      message: MSG.COUPON_VALUE_ALLOWED_RANGE,
                    },
                  ]}
                >
                  <InputNumber
                    min={couponType === 'DISCOUNT' ? 1 : 0.01}
                    max={couponType === 'DISCOUNT' ? 99 : undefined}
                    precision={couponType === 'DISCOUNT' ? 0 : 2}
                    style={{ width: '100%' }}
                    data-testid="coupon_value_input"
                  />
                </Form.Item>
              </Col>
            </Row>
            <Row gutter={16}>
              <Col span={12}>
                <Form.Item
                  name="expire_at"
                  label={MSG.EXPIRE_TIME}
                  rules={[{ required: true, message: MSG.SELECT_EXPIRE_TIME }]}
                >
                  <DatePicker
                    id="coupon_expire_value"
                    showTime
                    placeholder={MSG.EXPIRE_TIME_2}
                    style={{ width: '100%' }}
                    data-testid="coupon_expire_input"
                  />
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item name="enabled" label={MSG.ENABLED} valuePropName="checked">
                  <Switch
                    checkedChildren={MSG.ENABLED}
                    unCheckedChildren={MSG.COUPON_DISABLED}
                    data-testid="coupon_enabled_switch"
                  />
                </Form.Item>
              </Col>
            </Row>
          </Form>
        
      </Modal>
    </div>
  )
}
