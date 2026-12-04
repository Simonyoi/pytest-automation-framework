import {
  AlertOutlined,
  ArrowRightOutlined,
  ReloadOutlined,
  ShoppingCartOutlined,
  TagsOutlined,
} from '@ant-design/icons'
import {
  Button,
  Card,
  Col,
  Row,
  Space,
  Spin,
  Statistic,
  Table,
  Tag,
  Typography,
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { col } from '../utils/table'
import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiGet, getErrorMessage } from '../api/client'
import { notify } from '../api/notify'
import { ErrorState, emptyNode } from '../components/ListState'
import PageHeader from '../components/PageHeader'
import { MSG, MSG_TPL } from '../constants/messages'
import type { DashboardSummary, Product } from '../types'
import { formatCurrency, formatDateTime } from '../utils/format'

export default function DashboardPage() {
  const [data, setData] = useState<DashboardSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const navigate = useNavigate()

  const fetchSummary = useCallback(async (withToast = false) => {
    setLoading(true)
    setError(null)
    try {
      const summary = await apiGet<DashboardSummary>('/dashboard/summary')
      setData(summary)
      if (withToast) {
        notify.success(MSG.DASHBOARD_REFRESH_SUCCESS)
      }
    } catch (err) {
      const text = getErrorMessage(err, MSG.DASHBOARD_LOAD_FAILED)
      setError(text)
      notify.error(text)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void fetchSummary(false)
  }, [fetchSummary])

  const columns: ColumnsType<Product> = [
    {
      title: MSG.TEXT,
      dataIndex: 'name', onCell: col('name'),
      render: (_, record) => (
        <Space>
          {record.image_url ? (
            <img className="product-thumb" src={record.image_url} alt={record.name} />
          ) : null}
          <span>{record.name}</span>
        </Space>
      ),
    },
    { title: 'SKU', dataIndex: 'sku', onCell: col('sku'), render: (value) => <span className="mono">{value}</span> },
    { title: MSG.TEXT_15, dataIndex: 'category_name', onCell: col('category_name'), width: 120 },
    {
      title: MSG.STOCK,
      dataIndex: 'stock', onCell: col('stock'),
      width: 100,
      render: (value: number) => <Tag color={value <= 3 ? 'red' : 'orange'}>{value}</Tag>,
    },
    {
      title: MSG.PRICE,
      dataIndex: 'price', onCell: col('price'),
      width: 120,
      render: (value: number) => <span className="amount">{formatCurrency(value)}</span>,
    },
  ]

  return (
    <div
      data-page="dashboard"
      data-loading={loading ? 'true' : 'false'}
      data-total={data?.low_stock_count ?? 0}
      data-error={error ? 'true' : 'false'}
    >
      <PageHeader
        title={MSG.DASHBOARD}
        subtitle={MSG.AND_LOW_STOCK_ALERT_AND}
        testId="dashboard_title"
        extra={
          <Button
            icon={<ReloadOutlined />}
            loading={loading}
            data-testid="dashboard_refresh_btn"
            onClick={() => void fetchSummary(true)}
          >{MSG.REFRESH}</Button>
        }
      />
      {error ? (
        <ErrorState testId="dashboard_error" text={error} onRetry={() => void fetchSummary()} />
      ) : null}
      
        <Spin data-testid="dashboard_loading" data-state={loading ? 'loading' : 'ready'} spinning={loading} tip={MSG.DASHBOARD_LOADING}>
          <Row gutter={[16, 16]} className="dashboard-grid">
          <Col xs={24} sm={12} xl={6}>
            <Card className="stat-card" data-testid="dashboard_today_orders">
              <Statistic
                title={MSG.TODAY_ORDERS}
                value={data?.today_order_count ?? 0}
                prefix={<ShoppingCartOutlined />}
              />
              <div className="stat-helper">{MSG.BEIJING_DAY_HINT}</div>
            </Card>
          </Col>
          <Col xs={24} sm={12} xl={6}>
            <Card className="stat-card" data-testid="dashboard_today_gmv">
              <Statistic
                title={MSG.TODAY_GMV}
                value={(data?.today_gmv ?? 0) / 100}
                precision={2}
                prefix="¥"
              />
              <div className="stat-helper">{MSG.EXCLUDE_REFUNDED}</div>
            </Card>
          </Col>
          <Col xs={24} sm={12} xl={6}>
            <Card className="stat-card" data-testid="dashboard_total_products">
              <Statistic
                title={MSG.TOTAL_PRODUCTS}
                value={data?.total_products ?? 0}
                prefix={<TagsOutlined />}
              />
              <div className="stat-helper">{MSG.ALL_PRODUCTS_HINT}</div>
            </Card>
          </Col>
          <Col xs={24} sm={12} xl={6}>
            <Card className="stat-card" data-testid="dashboard_low_stock">
              <Statistic
                title={MSG.LOW_STOCK_ALERT}
                value={data?.low_stock_count ?? 0}
                prefix={<AlertOutlined />}
                valueStyle={{ color: (data?.low_stock_count ?? 0) > 0 ? '#d97706' : undefined }}
              />
              <div className="stat-helper">
                {MSG_TPL.LOW_STOCK_HELP(data?.low_stock_threshold ?? 10)}
              </div>
            </Card>
          </Col>
        </Row>

        <Card
          className="dashboard-section"
          title={MSG.LOW_STOCK_PRODUCTS}
          extra={
            <Button
              type="link"
              data-testid="dashboard_view_products_btn"
              onClick={() => navigate('/products')}
            >{MSG.GO_PRODUCTS}<ArrowRightOutlined />
            </Button>
          }
        >
          
            <Table<Product> data-testid="dashboard_low_stock_table"
              rowKey="id"
              size="small"
              columns={columns}
              dataSource={data?.low_stock_products ?? []}
              pagination={false}
              loading={loading}
              locale={{ emptyText: emptyNode('dashboard_low_stock_empty', MSG.EMPTY_LOW_STOCK_PRODUCTS) }}
            />
          
          <Typography.Text type="secondary" className="table-footer-tip" data-testid="dashboard_generated_at">
            {data?.generated_at ? MSG_TPL.GENERATED_AT(formatDateTime(data.generated_at)) : ''}
          </Typography.Text>
        </Card>
      </Spin>
      
    </div>
  )
}
