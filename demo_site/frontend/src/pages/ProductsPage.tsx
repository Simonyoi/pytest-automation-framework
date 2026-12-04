import {
  DeleteOutlined,
  EditOutlined,
  PictureOutlined,
  PlusOutlined,
  ReloadOutlined,
  SearchOutlined,
  UploadOutlined,
} from '@ant-design/icons'
import {
  Button,
  Card,
  Col,
  Form,
  Image,
  Input,
  InputNumber,
  Modal,
  Row,
  Space,
  Spin,
  Table,
  Tag,
  Upload,
} from 'antd'
import type { UploadFile, UploadProps } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { col } from '../utils/table'
import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  apiDelete,
  apiGet,
  apiPatch,
  apiPost,
  apiUpload,
  getErrorMessage,
} from '../api/client'
import { notify } from '../api/notify'
import AppCascader from '../components/AppCascader'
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
import type {
  Category,
  Paginated,
  Product,
  ProductStatus,
  UploadedFile,
} from '../types'
import { PRODUCT_STATUS_LABELS } from '../types'
import { centsToYuan, formatCurrency, yuanToCents } from '../utils/format'

const QUERY_DEFAULTS = {
  page: '1',
  page_size: '10',
  q: '',
  category_id: '',
  status: '',
  sort_by: 'created_at',
  sort_order: 'desc',
}

interface ProductFormValues {
  name: string
  sku: string
  category_path: Array<number | string>
  price_yuan: number
  stock: number
  status: ProductStatus
  description?: string
  image_url?: string
}

interface CascaderOption {
  label: string
  value: number
  children?: CascaderOption[]
}

function toCascaderOptions(categories: Category[]): CascaderOption[] {
  return categories.map((category) => ({
    label: category.name,
    value: category.id,
    children: category.children.length ? toCascaderOptions(category.children) : undefined,
  }))
}

function findCategoryPath(categories: Category[], categoryId: number): number[] | null {
  for (const category of categories) {
    if (category.id === categoryId) return [category.id]
    const childPath = findCategoryPath(category.children, categoryId)
    if (childPath) return [category.id, ...childPath]
  }
  return null
}

function collectCategoryName(categories: Category[], categoryId: number): string {
  for (const category of categories) {
    if (category.id === categoryId) return category.name
    const name = collectCategoryName(category.children, categoryId)
    if (name) return name
  }
  return ''
}

export default function ProductsPage() {
  const { values, setQuery } = useUrlQuery(QUERY_DEFAULTS)
  const role = useAuthStore((state) => state.user?.role)
  const canWrite = role === 'ADMIN' || role === 'OPERATOR'
  const [data, setData] = useState<Paginated<Product>>({
    items: [],
    total: 0,
    page: 1,
    page_size: 10,
  })
  const [categories, setCategories] = useState<Category[]>([])
  const [loading, setLoading] = useState(true)
  const [categoriesLoading, setCategoriesLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [searchText, setSearchText] = useState(values.q)
  const [modalOpen, setModalOpen] = useState(false)
  const [editingProduct, setEditingProduct] = useState<Product | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [actionLoading, setActionLoading] = useState<string | null>(null)
  const [uploading, setUploading] = useState(false)
  const [uploadList, setUploadList] = useState<UploadFile[]>([])
  const [imageUrl, setImageUrl] = useState<string | undefined>(undefined)
  const [form] = Form.useForm<ProductFormValues>()
  const submitGuard = useSubmitGuard()
  const { begin: beginRequest, isLatest } = useLatestRequest()

  const page = toPositiveInt(values.page, 1)
  const pageSize = toPositiveInt(values.page_size, 10)
  const cascaderOptions = useMemo(() => toCascaderOptions(categories), [categories])
  const filterCategoryPath = useMemo(() => {
    const id = Number(values.category_id)
    if (!id) return undefined
    return findCategoryPath(categories, id) ?? undefined
  }, [categories, values.category_id])

  useEffect(() => {
    setSearchText(values.q)
  }, [values.q])

  const fetchCategories = useCallback(async () => {
    setCategoriesLoading(true)
    try {
      const result = await apiGet<Category[]>('/categories')
      setCategories(result)
    } catch (error) {
      notify.error(getErrorMessage(error, MSG.LIST_LOAD_FAILED))
    } finally {
      setCategoriesLoading(false)
    }
  }, [])

  const fetchProducts = useCallback(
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
        if (values.category_id) params.category_id = values.category_id
        if (values.status) params.status = values.status
        const result = await apiGet<Paginated<Product>>('/products', { params })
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
      values.category_id,
      values.q,
      values.sort_by,
      values.sort_order,
      values.status,
    ],
  )

  useEffect(() => {
    void fetchCategories()
  }, [fetchCategories])

  useEffect(() => {
    void fetchProducts()
  }, [fetchProducts])

  const openCreate = () => {
    setEditingProduct(null)
    setImageUrl(undefined)
    setUploadList([])
    form.resetFields()
    form.setFieldsValue({ status: 'ON_SALE', stock: 0, price_yuan: 1 })
    setModalOpen(true)
  }

  const openEdit = (product: Product) => {
    setEditingProduct(product)
    setImageUrl(product.image_url ?? undefined)
    setUploadList(
      product.image_url
        ? [
            {
              uid: `existing-${product.id}`,
              name: product.image_url.split('/').pop() ?? 'image',
              status: 'done',
              url: product.image_url,
            },
          ]
        : [],
    )
    form.resetFields()
    const path = findCategoryPath(categories, product.category_id)
    form.setFieldsValue({
      name: product.name,
      sku: product.sku,
      category_path: path ?? [],
      price_yuan: centsToYuan(product.price),
      stock: product.stock,
      status: product.status,
      description: product.description ?? undefined,
      image_url: product.image_url ?? undefined,
    })
    setModalOpen(true)
  }

  const closeModal = () => {
    if (submitting || uploading) return
    setModalOpen(false)
    setEditingProduct(null)
    form.resetFields()
  }

  const handleUpload: UploadProps['customRequest'] = async (options) => {
    const file = options.file as File
    const formData = new FormData()
    formData.append('file', file)
    setUploading(true)
    try {
      const result = await apiUpload<UploadedFile>('/uploads/product-image', formData)
      setImageUrl(result.url)
      form.setFieldValue('image_url', result.url)
      setUploadList([
        {
          uid: result.filename,
          name: result.filename,
          status: 'done',
          url: result.url,
        },
      ])
      options.onSuccess?.(result)
      notify.success(MSG.UPLOAD_SUCCESS)
    } catch (error) {
      options.onError?.(error as Error)
      notify.error(getErrorMessage(error, MSG.UPLOAD_FAILED))
    } finally {
      setUploading(false)
    }
  }

  const beforeUpload: UploadProps['beforeUpload'] = (file) => {
    const allowed = ['image/png', 'image/jpeg', 'image/gif', 'image/webp']
    if (!allowed.includes(file.type)) {
      notify.error(MSG.IMAGE_TYPE_INVALID)
      return Upload.LIST_IGNORE
    }
    if (file.size > 2 * 1024 * 1024) {
      notify.error(MSG.IMAGE_SIZE_INVALID)
      return Upload.LIST_IGNORE
    }
    return true
  }

  const submitProduct = async () => {
    if (!submitGuard()) return
    try {
      const valuesToSubmit = await form.validateFields()
      const priceCents = yuanToCents(valuesToSubmit.price_yuan)
      if (priceCents <= 0) {
        notify.error(MSG.PRODUCT_PRICE_INVALID)
        return
      }
      const categoryId = Number(
        valuesToSubmit.category_path[valuesToSubmit.category_path.length - 1],
      )
      if (!categoryId) {
        notify.error(MSG.PRODUCT_CATEGORY_REQUIRED)
        return
      }
      const payload = {
        name: valuesToSubmit.name,
        sku: valuesToSubmit.sku,
        category_id: categoryId,
        price: priceCents,
        stock: valuesToSubmit.stock,
        status: valuesToSubmit.status,
        description: valuesToSubmit.description || null,
        image_url: imageUrl || null,
      }
      setSubmitting(true)
      if (editingProduct) {
        await apiPatch<Product>(`/products/${editingProduct.id}`, payload)
        notify.success(MSG.PRODUCT_UPDATE_SUCCESS)
      } else {
        await apiPost<Product>('/products', payload, { idempotent: true })
        notify.success(MSG.PRODUCT_CREATE_SUCCESS)
      }
      setModalOpen(false)
      setEditingProduct(null)
      await fetchProducts()
    } catch (error) {
      if (error && typeof error === 'object' && 'errorFields' in error) {
        return
      }
      notify.error(getErrorMessage(error, MSG.OPERATION_FAILED))
    } finally {
      setSubmitting(false)
    }
  }

  const toggleStatus = async (product: Product) => {
    const nextStatus: ProductStatus = product.status === 'ON_SALE' ? 'OFF_SALE' : 'ON_SALE'
    setActionLoading(`status-${product.id}`)
    try {
      await apiPatch<Product>(`/products/${product.id}/status`, { status: nextStatus })
      notify.success(MSG.PRODUCT_STATUS_SUCCESS)
      await fetchProducts()
    } catch (error) {
      notify.error(getErrorMessage(error, MSG.PRODUCT_STATUS_FAILED))
    } finally {
      setActionLoading(null)
    }
  }

  const deleteProduct = async (product: Product) => {
    setActionLoading(`delete-${product.id}`)
    try {
      await apiDelete(`/products/${product.id}`)
      notify.success(MSG.PRODUCT_DELETE_SUCCESS)
      await fetchProducts()
    } catch (error) {
      notify.error(getErrorMessage(error, MSG.PRODUCT_DELETE_FAILED))
    } finally {
      setActionLoading(null)
    }
  }

  const columns: ColumnsType<Product> = [
    {
      title: MSG.TEXT,
      dataIndex: 'name', onCell: col('name'),
      width: 260,
      render: (_, record) => (
        <Space>
          {record.image_url ? (
            <Image
              className="product-thumb"
              src={record.image_url}
              width={52}
              height={52}
              alt={record.name}
            />
          ) : (
            <div className="product-thumb" style={{ display: 'grid', placeItems: 'center' }}>
              <PictureOutlined />
            </div>
          )}
          <div>
            <div>{record.name}</div>
            <div className="mono muted">{record.sku}</div>
          </div>
        </Space>
      ),
    },
    {
      title: MSG.TEXT_15,
      dataIndex: 'category_name', onCell: col('category_name'),
      width: 130,
      render: (value: string | null, record) =>
        value || collectCategoryName(categories, record.category_id) || '-',
    },
    {
      title: MSG.PRICE,
      dataIndex: 'price', onCell: col('price'),
      width: 120,
      render: (value: number) => <span className="amount">{formatCurrency(value)}</span>,
    },
    {
      title: MSG.STOCK,
      dataIndex: 'stock', onCell: col('stock'),
      width: 100,
      render: (value: number) => (
        <Tag color={value === 0 ? 'red' : value <= 10 ? 'orange' : 'green'}>{value}</Tag>
      ),
    },
    {
      title: MSG.STATUS,
      dataIndex: 'status', onCell: col('status'),
      width: 100,
      render: (status: ProductStatus) => (
        <Tag color={status === 'ON_SALE' ? 'green' : 'default'}>
          {PRODUCT_STATUS_LABELS[status]}
        </Tag>
      ),
    },
    {
      title: MSG.TEXT_28,
      dataIndex: 'created_at', onCell: col('created_at'),
      width: 170,
      render: (value: string) => value.replace('T', ' ').slice(0, 19),
    },
    {
      title: MSG.TEXT_7,
      key: 'actions',
      onCell: col('actions'),
      width: 220,
      fixed: 'right',
      render: (_, record) =>
        canWrite ? (
          <Space size={4}>
            <Button
              type="link"
              size="small"
              icon={<EditOutlined />}
              data-testid={`product_edit_btn_${record.id}`}
              onClick={() => openEdit(record)}
            >{MSG.EDIT_2}</Button>
            <Button
              type="link"
              size="small"
              loading={actionLoading === `status-${record.id}`}
              data-testid={`product_toggle_status_btn_${record.id}`}
              onClick={() => void toggleStatus(record)}
            >
              {record.status === 'ON_SALE' ? MSG.TEXT_29 : MSG.TEXT_30}
            </Button>
            <ConfirmButton
              testId={`product_delete_btn_${record.id}`}
              confirmTestId={`product_delete_confirm_btn_${record.id}`}
              cancelTestId={`product_delete_cancel_btn_${record.id}`}
              type="link"
              size="small"
              danger
              icon={<DeleteOutlined />}
              loading={actionLoading === `delete-${record.id}`}
              title={MSG.CONFIRM_DELETE_PRODUCT}
              description={MSG.REFERENCED_CANNOT_DELETE}
              okText={MSG.DELETE}
              onConfirm={() => void deleteProduct(record)}
            >{MSG.DELETE}</ConfirmButton>
          </Space>
        ) : (
          <span className="muted">{MSG.READONLY}</span>
        ),
    },
  ]

  return (
    <div
      data-page="product-list"
      data-loading={loading || categoriesLoading ? 'true' : 'false'}
      data-total={data.total}
      data-error={error ? 'true' : 'false'}
    >
      <PageHeader
        title={MSG.PRODUCT_MANAGEMENT}
        subtitle={MSG.UPLOAD_AND_PRICE_STOCK}
        testId="product_title"
        extra={
          <Space>
            <Button
              icon={<ReloadOutlined />}
              loading={loading}
              data-testid="product_refresh_btn"
              onClick={() => void fetchProducts(true)}
            >{MSG.REFRESH}</Button>
            {canWrite ? (
              <Button
                type="primary"
                icon={<PlusOutlined />}
                disabled={categoriesLoading}
                data-testid="product_add_btn"
                onClick={openCreate}
              >{MSG.ADD_3}</Button>
            ) : null}
          </Space>
        }
      />

      <Card className="filter-card">
        <div className="filter-row">
          <Input.Search
            allowClear
            placeholder={MSG.SEARCH_PRODUCT_HINT}
            value={searchText}
            onChange={(event) => setSearchText(event.target.value)}
            onSearch={(value) => setQuery({ q: value.trim() })}
            enterButton={<SearchOutlined />}
            style={{ width: 240 }}
            data-testid="product_search_input"
          />
          
          <Spin spinning={categoriesLoading} size="small">
            <AppCascader data-testid="product_category_filter"
              allowClear
              changeOnSelect
              placeholder={MSG.PRODUCT_CATEGORY}
              options={cascaderOptions}
              value={filterCategoryPath}
              onChange={(value) =>
                setQuery({
                  category_id:
                    value && value.length ? String(value[value.length - 1]) : '',
                })
              }
                style={{ width: 180 }}
              />
            </Spin>
          
          <Select
            allowClear
            placeholder={MSG.STATUS}
            value={values.status || undefined}
            options={Object.entries(PRODUCT_STATUS_LABELS).map(([value, label]) => ({
              value,
              label,
            }))}
            onChange={(value) => setQuery({ status: value ?? '' })}
            style={{ width: 130 }}
            data-testid="product_status_filter"
          />
          <Select
            value={values.sort_by}
            options={[
              { value: 'created_at', label: MSG.TEXT_12 },
              { value: 'price', label: MSG.PRICE_3 },
              { value: 'stock', label: MSG.STOCK_2 },
              { value: 'name', label: MSG.TEXT_31 },
            ]}
            onChange={(value) => setQuery({ sort_by: value })}
            style={{ width: 150 }}
            data-testid="product_sort_by_select"
          />
          <Select
            value={values.sort_order}
            options={[
              { value: 'desc', label: MSG.DESC },
              { value: 'asc', label: MSG.ASC },
            ]}
            onChange={(value) => setQuery({ sort_order: value })}
            style={{ width: 100 }}
            data-testid="product_sort_order_select"
          />
          <Button
            icon={<ReloadOutlined />}
            data-testid="product_reset_filter_btn"
            onClick={() => {
              setSearchText('')
              setQuery({
                q: '',
                category_id: '',
                status: '',
                sort_by: 'created_at',
                sort_order: 'desc',
                page: '1',
              })
            }}
          >{MSG.RESET}</Button>
        </div>
      </Card>

      {error ? (
        <ErrorState testId="product_error" text={error} onRetry={() => void fetchProducts()} />
      ) : null}

      <Card className="table-card">
        <div className="table-wrapper">
          
            <Table<Product> data-testid="product_table"
              rowKey="id"
              loading={loading}
              columns={columns}
              dataSource={data.items}
              scroll={{ x: 1100 }}
              locale={{ emptyText: emptyNode('product_empty', MSG.EMPTY_4) }}
              pagination={pager({
                page,
                pageSize,
                total: data.total,
                testId: 'product_pager',
                onChange: (nextPage, nextSize) =>
                  setQuery({ page: nextPage, page_size: nextSize }),
              })}
            />
          
        </div>
      </Card>

      <Modal
        open={modalOpen}
        title={editingProduct ? MSG.EDIT_3 : MSG.ADD_3}
        onCancel={closeModal}
        width={720}
        maskClosable={false}
        forceRender
        footer={[
          <Button key="cancel" data-testid="product_cancel_btn" onClick={closeModal}>{MSG.CANCEL}</Button>,
          <Button
            key="submit"
            type="primary"
            loading={submitting}
            disabled={uploading}
            data-testid="product_submit_btn"
            onClick={() => void submitProduct()}
          >{MSG.SAVE}</Button>,
        ]}
      >
        
          <Form data-testid="product_modal" data-state={modalOpen ? 'open' : 'closed'} form={form} layout="vertical" requiredMark={false}>
            <Row gutter={16}>
              <Col span={12}>
                <Form.Item
                  name="name"
                  label={MSG.PRODUCT_NAME}
                  rules={[
                    { required: true, message: MSG.INPUT_PRODUCT_NAME },
                    { max: 100, message: MSG.PRODUCT_NAME_MAX_LENGTH_100_CHARS },
                  ]}
                >
                  <Input placeholder={MSG.EXAMPLE_PHONE_PRO} data-testid="product_name_input" />
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item
                  name="sku"
                  label="SKU"
                  rules={[
                    { required: true, message: MSG.INPUT_SKU },
                    {
                      pattern: /^[A-Za-z0-9_-]{3,50}$/,
                      message: MSG.SKU_INCLUDE_LETTER_DIGIT_OR_3_50,
                    },
                  ]}
                >
                  <Input placeholder="PHONE-001" data-testid="product_sku_input" />
                </Form.Item>
              </Col>
            </Row>
            <Row gutter={16}>
              <Col span={12}>
                <Form.Item
                  name="category_path"
                  label={MSG.PRODUCT_CATEGORY}
                  rules={[{ required: true, message: MSG.SELECT_PRODUCT_CATEGORY }]}
                >
                  <AppCascader
                    placeholder={MSG.SELECT_2}
                    options={cascaderOptions}
                    changeOnSelect
                    style={{ width: '100%' }}
                    data-testid="product_category_select"
                  />
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item name="status" label={MSG.STATUS} rules={[{ required: true }]}>
                  <Select
                    options={Object.entries(PRODUCT_STATUS_LABELS).map(([value, label]) => ({
                      value,
                      label,
                    }))}
                    data-testid="product_status_select"
                  />
                </Form.Item>
              </Col>
            </Row>
            <Row gutter={16}>
              <Col span={12}>
                <Form.Item
                  name="price_yuan"
                  label={MSG.PRICE_2}
                  rules={[
                    { required: true, message: MSG.INPUT_PRICE },
                    {
                      type: 'number',
                      min: 0.01,
                      message: MSG.PRICE_MUST_GREATER_THAN_0,
                    },
                  ]}
                >
                  <InputNumber
                    min={0.01}
                    precision={2}
                    step={1}
                    style={{ width: '100%' }}
                    prefix="¥"
                    data-testid="product_price_input"
                  />
                </Form.Item>
              </Col>
              <Col span={12}>
                <Form.Item
                  name="stock"
                  label={MSG.STOCK}
                  rules={[
                    { required: true, message: MSG.INPUT_STOCK },
                    {
                      type: 'integer',
                      min: 0,
                      message: MSG.STOCK_MUST_GREATER_THAN_EQUAL_0_INTEGER,
                    },
                  ]}
                >
                  <InputNumber
                    min={0}
                    precision={0}
                    step={1}
                    style={{ width: '100%' }}
                    data-testid="product_stock_input"
                  />
                </Form.Item>
              </Col>
            </Row>
            <Form.Item name="description" label={MSG.PRODUCT_DESCRIPTION}>
              <Input.TextArea
                rows={3}
                maxLength={500}
                showCount
                placeholder={MSG.TEXT_500}
                data-testid="product_description_input"
              />
            </Form.Item>
            <Form.Item name="image_url" hidden>
              <Input />
            </Form.Item>
            <Form.Item label={MSG.TEXT_27}>
              
                <Spin spinning={uploading} tip={MSG.IMAGE_UPLOADING}>
                  <Upload data-testid="product_image_upload"
                    id="product_image_file_input"
                    listType="picture-card"
                    maxCount={1}
                    accept="image/png,image/jpeg,image/gif,image/webp"
                    customRequest={handleUpload}
                    beforeUpload={beforeUpload}
                    fileList={uploadList}
                    onRemove={() => {
                      setUploadList([])
                      setImageUrl(undefined)
                      form.setFieldValue('image_url', undefined)
                      return true
                    }}
                  >
                    {uploadList.length >= 1 ? null : (
                      <div>
                        <UploadOutlined />
                        <div style={{ marginTop: 8 }}>
                          <span data-testid="product_image_upload_btn">{MSG.UPLOAD_IMAGE}</span>
                        </div>
                      </div>
                    )}
                  </Upload>
                </Spin>
                <span className="form-hint">{MSG.PNG_JPEG_GIF_WEBP_2MB}</span>
              
            </Form.Item>
          </Form>
        
      </Modal>
    </div>
  )
}
