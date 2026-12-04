import {
  CheckCircleOutlined,
  EyeOutlined,
  PlusOutlined,
  ReloadOutlined,
  RocketOutlined,
  SearchOutlined,
  UndoOutlined,
  WalletOutlined,
} from '@ant-design/icons'
import {
  Button,
  Card,
  DatePicker,
  Descriptions,
  Drawer,
  Empty,
  Input,
  Space,
  Spin,
  Table,
  Tag,
  Typography,
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { col } from '../utils/table'
import dayjs, { type Dayjs } from 'dayjs'
import { useCallback, useEffect, useState } from 'react'
import { apiGet, apiPatch, apiPost, getErrorMessage } from '../api/client'
import { notify } from '../api/notify'
import Select from '../components/AppSelect'
import ConfirmButton from '../components/ConfirmButton'
import { ErrorState, emptyNode } from '../components/ListState'
import OrderCreateModal from '../components/OrderCreateModal'
import PageHeader from '../components/PageHeader'
import { overflowPage, pager } from '../components/pager'
import { MSG } from '../constants/messages'
import { useLatestRequest } from '../hooks/useLatestRequest'
import { toPositiveInt, useUrlQuery } from '../hooks/useUrlQuery'
import { useAuthStore } from '../stores/auth'
import type { Order, OrderItem, OrderStatus, Paginated } from '../types'
import { ORDER_STATUS_LABELS } from '../types'
import {
  ORDER_STATUS_COLORS,
  formatCurrency,
  formatDateTime,
} from '../utils/format'

const { RangePicker } = DatePicker

const QUERY_DEFAULTS = {
  page: '1',
  page_size: '10',
  q: '',
  status: '',
  start_date: '',
  end_date: '',
  sort_by: 'created_at',
  sort_order: 'desc',
}

export default function OrdersPage() {
  const { values, setQuery } = useUrlQuery(QUERY_DEFAULTS)
  const role = useAuthStore((state) => state.user?.role)
  const canWrite = role === 'ADMIN' || role === 'OPERATOR'
  // Refunds move money, so they are an ADMIN-only action on both ends.
  const canRefund = role === 'ADMIN'
  const [data, setData] = useState<Paginated<Order>>({
    items: [],
    total: 0,
    page: 1,
    page_size: 10,
  })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [searchText, setSearchText] = useState(values.q)
  const [actionLoading, setActionLoading] = useState<string | null>(null)
  const [detailOpen, setDetailOpen] = useState(false)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detail, setDetail] = useState<Order | null>(null)
  const [createOpen, setCreateOpen] = useState(false)
  const { begin: beginRequest, isLatest } = useLatestRequest()

  const page = toPositiveInt(values.page, 1)
  const pageSize = toPositiveInt(values.page_size, 10)

  useEffect(() => {
    setSearchText(values.q)
  }, [values.q])

  const fetchOrders = useCallback(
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
        if (values.status) params.status = values.status
        if (values.start_date) params.start_date = values.start_date
        if (values.end_date) params.end_date = values.end_date
        const result = await apiGet<Paginated<Order>>('/orders', { params })
        if (!isLatest(requestId)) return
        setData(result)
        const fallback = overflowPage(result.total, page, pageSize)
        if (fallback !== null) {
          notify.warning(MSG.PAGE_OUT_OF_RANGE)
          setQuery({ page: fallback })
          return
        }
        if (withToast) notify.success(MSG.ORDER_REFRESH_SUCCESS)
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
      values.end_date,
      values.q,
      values.sort_by,
      values.sort_order,
      values.start_date,
      values.status,
    ],
  )

  useEffect(() => {
    void fetchOrders()
  }, [fetchOrders])

  const openDetail = async (order: Order) => {
    setDetailOpen(true)
    setDetail(order)
    setDetailLoading(true)
    try {
      const result = await apiGet<Order>(`/orders/${order.id}`)
      setDetail(result)
    } catch (error) {
      notify.error(getErrorMessage(error, MSG.ORDER_DETAIL_FAILED))
    } finally {
      setDetailLoading(false)
    }
  }

  const updateStatus = async (order: Order, status: OrderStatus) => {
    setActionLoading(`status-${order.id}`)
    try {
      const updated = await apiPatch<Order>(`/orders/${order.id}/status`, { status })
      notify.success(MSG.ORDER_STATUS_SUCCESS)
      if (detail?.id === order.id) setDetail(updated)
      await fetchOrders()
    } catch (error) {
      notify.error(getErrorMessage(error, MSG.ORDER_STATUS_FAILED))
    } finally {
      setActionLoading(null)
    }
  }

  const refundOrder = async (order: Order) => {
    setActionLoading(`refund-${order.id}`)
    try {
      const updated = await apiPost<Order>(`/orders/${order.id}/refund`, {})
      notify.success(MSG.ORDER_REFUND_SUCCESS)
      if (detail?.id === order.id) setDetail(updated)
      await fetchOrders()
    } catch (error) {
      notify.error(getErrorMessage(error, MSG.ORDER_REFUND_FAILED))
    } finally {
      setActionLoading(null)
    }
  }

  const rangeValue: [Dayjs, Dayjs] | null =
    values.start_date && values.end_date
      ? [dayjs(values.start_date), dayjs(values.end_date)]
      : null

  const actionButtons = (order: Order) => {
    if (!canWrite) return <span className="muted">{MSG.READONLY}</span>
    return (
      <Space size={2} wrap>
        {order.status === 'PENDING_PAID' && (
          <Button
            type="link"
            size="small"
            icon={<WalletOutlined />}
            loading={actionLoading === `status-${order.id}`}
            data-testid={`order_pay_btn_${order.id}`}
            onClick={() => void updateStatus(order, 'PAID')}
          >{MSG.MARK_PAID}</Button>
        )}
        {order.status === 'PAID' && (
          <Button
            type="link"
            size="small"
            icon={<RocketOutlined />}
            loading={actionLoading === `status-${order.id}`}
            data-testid={`order_ship_btn_${order.id}`}
            onClick={() => void updateStatus(order, 'SHIPPED')}
          >{MSG.SHIP}</Button>
        )}
        {order.status === 'SHIPPED' && (
          <Button
            type="link"
            size="small"
            icon={<CheckCircleOutlined />}
            loading={actionLoading === `status-${order.id}`}
            data-testid={`order_complete_btn_${order.id}`}
            onClick={() => void updateStatus(order, 'COMPLETED')}
          >{MSG.COMPLETE}</Button>
        )}
        {['PAID', 'SHIPPED', 'COMPLETED'].includes(order.status) && canRefund && (
          <ConfirmButton
            testId={`order_refund_btn_${order.id}`}
            confirmTestId={`order_refund_confirm_btn_${order.id}`}
            cancelTestId={`order_refund_cancel_btn_${order.id}`}
            type="link"
            size="small"
            danger
            icon={<UndoOutlined />}
            loading={actionLoading === `refund-${order.id}`}
            title={MSG.CONFIRM_REFUND_ACTION}
            description={MSG.REFUND_STOCK_REFUND}
            okText={MSG.CONFIRM_REFUND}
            onConfirm={() => void refundOrder(order)}
          >{MSG.REFUND}</ConfirmButton>
        )}
      </Space>
    )
  }

  const columns: ColumnsType<Order> = [
    {
      title: MSG.ORDER_NO,
      dataIndex: 'order_no', onCell: col('order_no'),
      width: 210,
      render: (value: string) => <span className="mono">{value}</span>,
    },
    {
      title: MSG.TEXT_19,
      key: 'user',
      onCell: col('user'),
      width: 210,
      render: (_, record) => (
        <div>
          <div>{record.user_nickname ?? '-'}</div>
          <div className="mono muted">{record.user_email ?? '-'}</div>
        </div>
      ),
    },
    {
      title: MSG.TEXT_21,
      dataIndex: 'total_amount', onCell: col('total_amount'),
      width: 130,
      render: (value: number) => <span className="amount">{formatCurrency(value)}</span>,
    },
    {
      title: MSG.STATUS,
      dataIndex: 'status', onCell: col('status'),
      width: 110,
      render: (status: OrderStatus) => (
        <Tag color={ORDER_STATUS_COLORS[status]}>{ORDER_STATUS_LABELS[status]}</Tag>
      ),
    },
    {
      title: MSG.TEXT_20,
      dataIndex: 'created_at', onCell: col('created_at'),
      width: 180,
      render: (value: string) => formatDateTime(value),
    },
    {
      title: MSG.TEXT_7,
      key: 'actions',
      onCell: col('actions'),
      width: 290,
      fixed: 'right',
      render: (_, record) => (
        <Space size={2} wrap>
          <Button
            type="link"
            size="small"
            icon={<EyeOutlined />}
            data-testid={`order_detail_btn_${record.id}`}
            onClick={() => void openDetail(record)}
          >{MSG.DETAIL}</Button>
          {actionButtons(record)}
        </Space>
      ),
    },
  ]

  const itemColumns: ColumnsType<OrderItem> = [
    {
      title: MSG.TEXT,
      key: 'product',
      onCell: col('product'),
      render: (_, record) => (
        <div>
          <div>{record.product_name ?? '-'}</div>
          <div className="mono muted">{record.product_sku ?? '-'}</div>
        </div>
      ),
    },
    { title: MSG.TEXT_22, dataIndex: 'unit_price', onCell: col('unit_price'), width: 110, render: (v: number) => formatCurrency(v) },
    { title: MSG.TEXT_2, dataIndex: 'quantity', onCell: col('quantity'), width: 80 },
    {
      title: MSG.TEXT_23,
      key: 'subtotal',
      onCell: col('subtotal'),
      width: 120,
      render: (_, record) => formatCurrency(record.unit_price * record.quantity),
    },
  ]

  return (
    <div
      data-page="order-list"
      data-loading={loading ? 'true' : 'false'}
      data-total={data.total}
      data-error={error ? 'true' : 'false'}
    >
      <PageHeader
        title={MSG.ORDER_MANAGEMENT}
        subtitle={MSG.STATUS_RANGE_AND_ORDER_NO_STATUS_422}
        testId="order_title"
        extra={
          <Space>
            <Button
              icon={<ReloadOutlined />}
              loading={loading}
              data-testid="order_refresh_btn"
              onClick={() => void fetchOrders(true)}
            >{MSG.REFRESH}</Button>
            {canWrite ? (
              <Button
                type="primary"
                icon={<PlusOutlined />}
                data-testid="order_create_btn"
                onClick={() => setCreateOpen(true)}
              >{MSG.ADD}</Button>
            ) : null}
          </Space>
        }
      />

      <Card className="filter-card">
        <div className="filter-row">
          <Input.Search
            allowClear
            placeholder={MSG.SEARCH_ORDER_HINT}
            value={searchText}
            onChange={(event) => setSearchText(event.target.value)}
            onSearch={(value) => setQuery({ q: value.trim() })}
            enterButton={<SearchOutlined />}
            style={{ width: 240 }}
            data-testid="order_search_input"
          />
          <Select
            allowClear
            placeholder={MSG.ORDER_STATUS}
            value={values.status || undefined}
            options={Object.entries(ORDER_STATUS_LABELS).map(([value, label]) => ({
              value,
              label,
            }))}
            onChange={(value) => setQuery({ status: value ?? '' })}
            style={{ width: 140 }}
            data-testid="order_status_select"
          />
          
            <RangePicker data-testid="order_date_range"
              id={{ start: 'order_start_date', end: 'order_end_date' }}
              placeholder={[MSG.START_DATE, MSG.END_DATE]}
              value={rangeValue}
              allowClear
              onChange={(dates) => {
                const start = dates?.[0]?.format('YYYY-MM-DD') ?? ''
                const end = dates?.[1]?.format('YYYY-MM-DD') ?? ''
                setQuery({ start_date: start, end_date: end })
              }}
            />
          
          <Select
            value={values.sort_by}
            options={[
              { value: 'created_at', label: MSG.TEXT_24 },
              { value: 'total_amount', label: MSG.TEXT_25 },
              { value: 'order_no', label: MSG.ORDER_NO_2 },
            ]}
            onChange={(value) => setQuery({ sort_by: value })}
            style={{ width: 130 }}
            data-testid="order_sort_by_select"
          />
          <Select
            value={values.sort_order}
            options={[
              { value: 'desc', label: MSG.DESC },
              { value: 'asc', label: MSG.ASC },
            ]}
            onChange={(value) => setQuery({ sort_order: value })}
            style={{ width: 120 }}
            data-testid="order_sort_select"
          />
          <Button
            icon={<ReloadOutlined />}
            data-testid="order_reset_filter_btn"
            onClick={() => {
              setSearchText('')
              setQuery({
                q: '',
                status: '',
                start_date: '',
                end_date: '',
                sort_by: 'created_at',
                sort_order: 'desc',
                page: '1',
              })
            }}
          >{MSG.RESET}</Button>
        </div>
      </Card>

      {error ? (
        <ErrorState testId="order_error" text={error} onRetry={() => void fetchOrders()} />
      ) : null}

      <Card className="table-card">
        <div className="table-wrapper">
          
            <Table<Order> data-testid="order_table"
              rowKey="id"
              loading={loading}
              columns={columns}
              dataSource={data.items}
              scroll={{ x: 1180 }}
              locale={{ emptyText: emptyNode('order_empty', MSG.EMPTY_3) }}
              pagination={pager({
                page,
                pageSize,
                total: data.total,
                testId: 'order_pager',
                onChange: (nextPage, nextSize) =>
                  setQuery({ page: nextPage, page_size: nextSize }),
              })}
            />
          
        </div>
      </Card>

      <Drawer
        title={MSG.ORDER_DETAIL}
        width={680}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        destroyOnClose
      >
        
          <Spin data-testid="order_detail_drawer" data-state={detailLoading ? 'loading' : detail ? 'ready' : 'empty'} spinning={detailLoading}>
            {detail ? (
              <>
                <div className="order-detail-summary">
                  <div className="detail-box">
                    <div className="detail-label">{MSG.ORDER_NO}</div>
                    <div className="detail-value mono">{detail.order_no}</div>
                  </div>
                  <div className="detail-box">
                    <div className="detail-label">{MSG.STATUS}</div>
                    <div className="detail-value">
                      <Tag color={ORDER_STATUS_COLORS[detail.status]}>
                        {ORDER_STATUS_LABELS[detail.status]}
                      </Tag>
                    </div>
                  </div>
                  <div className="detail-box">
                    <div className="detail-label">{MSG.ORDER_AMOUNT}</div>
                    <div className="detail-value amount">
                      {formatCurrency(detail.total_amount)}
                    </div>
                  </div>
                </div>
                <Descriptions column={1} bordered size="small">
                  <Descriptions.Item label={MSG.TEXT_19}>
                    {detail.user_nickname}（{detail.user_email}）
                  </Descriptions.Item>
                  <Descriptions.Item label={MSG.ID}>{detail.user_id}</Descriptions.Item>
                  <Descriptions.Item label={MSG.TEXT_20}>
                    {formatDateTime(detail.created_at)}
                  </Descriptions.Item>
                </Descriptions>
                <Typography.Title level={5} style={{ marginTop: 24 }}>{MSG.TEXT_26}</Typography.Title>
                
                  <Table<OrderItem> data-testid="order_detail_items_table"
                    rowKey="id"
                    size="small"
                    columns={itemColumns}
                    dataSource={detail.items}
                    pagination={false}
                    locale={{ emptyText: <Empty description={MSG.EMPTY_2} /> }}
                  />
                
              </>
            ) : (
              <Empty description={MSG.EMPTY_ORDER_DETAIL} />
            )}
          </Spin>
        
      </Drawer>

      <OrderCreateModal
        open={createOpen}
        role={role}
        onClose={() => setCreateOpen(false)}
        onCreated={() => void fetchOrders()}
      />
    </div>
  )
}
