import { Form, InputNumber, Modal, Space, Button } from 'antd'
import { useEffect, useState } from 'react'
import { apiGet, apiPost, getErrorMessage } from '../api/client'
import { notify } from '../api/notify'
import Select from './AppSelect'
import { MSG, MSG_TPL } from '../constants/messages'
import type { Order, Paginated, Product, User, UserRole } from '../types'

interface OrderCreateForm {
  user_id?: number
  product_id: number
  quantity: number
}

interface Props {
  open: boolean
  role?: UserRole
  onClose: () => void
  onCreated: () => void
}

/**
 * "New order" dialog.
 *
 * Only ADMIN may attribute an order to another user (the backend enforces the
 * same rule), so the customer selector is hidden for operators.
 */
export default function OrderCreateModal({ open, role, onClose, onCreated }: Props) {
  const isAdmin = role === 'ADMIN'
  const [form] = Form.useForm<OrderCreateForm>()
  const [products, setProducts] = useState<Product[]>([])
  const [users, setUsers] = useState<User[]>([])
  const [loading, setLoading] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!open) return
    let cancelled = false
    setLoading(true)
    const productsRequest = apiGet<Paginated<Product>>('/products', {
      params: { page: 1, page_size: 100, status: 'ON_SALE' },
    })
    const usersRequest = isAdmin
      ? apiGet<Paginated<User>>('/users', {
          params: { page: 1, page_size: 100, status: 'ACTIVE' },
        })
      : Promise.resolve<Paginated<User>>({ items: [], total: 0, page: 1, page_size: 10 })

    Promise.all([productsRequest, usersRequest])
      .then(([productPage, userPage]) => {
        if (cancelled) return
        setProducts(productPage.items)
        setUsers(userPage.items)
      })
      .catch((error) => {
        if (!cancelled) notify.error(getErrorMessage(error, MSG.LIST_LOAD_FAILED))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [open, isAdmin])

  useEffect(() => {
    if (open) form.resetFields()
  }, [open, form])

  const submit = async () => {
    try {
      const values = await form.validateFields()
      setSubmitting(true)
      await apiPost<Order>(
        '/orders',
        {
          user_id: values.user_id ?? null,
          items: [{ product_id: values.product_id, quantity: values.quantity }],
        },
        { idempotent: true },
      )
      notify.success(MSG.ORDER_CREATE_SUCCESS)
      onCreated()
      onClose()
    } catch (error) {
      if (error && typeof error === 'object' && 'errorFields' in error) return
      notify.error(getErrorMessage(error, MSG.ORDER_CREATE_FAILED))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      open={open}
      title={MSG.ADD}
      onCancel={onClose}
      maskClosable={false}
      confirmLoading={submitting}
      footer={[
        <Button key="cancel" data-testid="order_create_cancel_btn" onClick={onClose}>{MSG.CANCEL}</Button>,
        <Button
          key="submit"
          type="primary"
          loading={submitting}
          data-testid="order_create_submit_btn"
          onClick={() => void submit()}
        >{MSG.TEXT_3}</Button>,
      ]}
    >
      
        <Form data-testid="order_create_modal" data-state={open ? 'open' : 'closed'} form={form} layout="vertical" requiredMark={false}>
          {isAdmin ? (
            <Form.Item name="user_id" label={MSG.CUSTOMER}>
              <Select
                allowClear
                showSearch
                loading={loading}
                placeholder={MSG.CUSTOMER_2}
                optionFilterProp="label"
                options={users.map((user) => ({
                  value: user.id,
                  label: `${user.nickname}（${user.email}）`,
                }))}
                data-testid="order_create_customer_select"
              />
            </Form.Item>
          ) : null}
          <Form.Item
            name="product_id"
            label={MSG.TEXT}
            rules={[{ required: true, message: MSG.SELECT }]}
          >
            <Select
              showSearch
              loading={loading}
              placeholder={MSG.ON_SALE_PRODUCT}
              optionFilterProp="label"
              options={products.map((product) => ({
                value: product.id,
                label: MSG_TPL.PRODUCT_OPTION(product.name, product.sku, product.stock),
              }))}
              data-testid="order_create_product_select"
            />
          </Form.Item>
          <Form.Item
            name="quantity"
            label={MSG.TEXT_2}
            initialValue={1}
            rules={[{ required: true, message: MSG.INPUT }]}
          >
            <InputNumber
              min={1}
              max={999}
              precision={0}
              style={{ width: '100%' }}
              data-testid="order_create_quantity_input"
            />
          </Form.Item>
          <Space>
            <span className="form-hint">{MSG.NOW_DEDUCT_STOCK_STOCK_INSUFFICIENT_409}</span>
          </Space>
        </Form>
      
    </Modal>
  )
}
