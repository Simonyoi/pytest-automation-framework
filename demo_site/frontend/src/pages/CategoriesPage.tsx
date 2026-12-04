import { DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons'
import { Button, Card, Form, Input, InputNumber, Modal, Space, Table, Tag } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { apiDelete, apiGet, apiPatch, apiPost, getErrorMessage } from '../api/client'
import { notify } from '../api/notify'
import Select from '../components/AppSelect'
import ConfirmButton from '../components/ConfirmButton'
import { ErrorState, emptyNode } from '../components/ListState'
import PageHeader from '../components/PageHeader'
import { MSG, MSG_TPL } from '../constants/messages'
import { useSubmitGuard } from '../hooks/useSubmitGuard'
import { useAuthStore } from '../stores/auth'
import type { Category } from '../types'
import { col } from '../utils/table'

interface FlatCategory extends Category {
  depth: number
}

interface CategoryFormValues {
  name: string
  parent_id?: number
  sort: number
}

function flatten(nodes: Category[], depth = 0): FlatCategory[] {
  return nodes.flatMap((node) => [
    { ...node, depth },
    ...flatten(node.children, depth + 1),
  ])
}

function collectIds(node: Category): number[] {
  return [node.id, ...node.children.flatMap(collectIds)]
}

export default function CategoriesPage() {
  const role = useAuthStore((state) => state.user?.role)
  const canWrite = role === 'ADMIN' || role === 'OPERATOR'
  const [tree, setTree] = useState<Category[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<FlatCategory | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [form] = Form.useForm<CategoryFormValues>()
  const submitGuard = useSubmitGuard()

  const flat = useMemo(() => flatten(tree), [tree])

  const fetchCategories = useCallback(async (withToast = false) => {
    setLoading(true)
    setError(null)
    try {
      const result = await apiGet<Category[]>('/categories')
      setTree(result)
      if (withToast) notify.success(MSG.LIST_REFRESH_SUCCESS)
    } catch (err) {
      const text = getErrorMessage(err, MSG.LIST_LOAD_FAILED)
      setError(text)
      notify.error(text)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void fetchCategories()
  }, [fetchCategories])

  const openCreate = () => {
    setEditing(null)
    form.resetFields()
    form.setFieldsValue({ sort: 0 })
    setModalOpen(true)
  }

  const openEdit = (record: FlatCategory) => {
    setEditing(record)
    form.resetFields()
    form.setFieldsValue({
      name: record.name,
      parent_id: record.parent_id ?? undefined,
      sort: record.sort,
    })
    setModalOpen(true)
  }

  const closeModal = () => {
    if (submitting) return
    setModalOpen(false)
    setEditing(null)
    form.resetFields()
  }

  const submit = async () => {
    if (!submitGuard()) return
    try {
      const values = await form.validateFields()
      setSubmitting(true)
      const payload = {
        name: values.name,
        parent_id: values.parent_id ?? null,
        sort: values.sort ?? 0,
      }
      if (editing) {
        await apiPatch<Category>(`/categories/${editing.id}`, payload)
        notify.success(MSG.CATEGORY_UPDATE_SUCCESS)
      } else {
        await apiPost<Category>('/categories', payload, { idempotent: true })
        notify.success(MSG.CATEGORY_CREATE_SUCCESS)
      }
      setModalOpen(false)
      setEditing(null)
      await fetchCategories()
    } catch (err) {
      if (err && typeof err === 'object' && 'errorFields' in err) return
      notify.error(getErrorMessage(err, MSG.OPERATION_FAILED))
    } finally {
      setSubmitting(false)
    }
  }

  const remove = async (record: FlatCategory) => {
    try {
      await apiDelete(`/categories/${record.id}`)
      notify.success(MSG.CATEGORY_DELETE_SUCCESS)
      await fetchCategories()
    } catch (err) {
      notify.error(getErrorMessage(err, MSG.CATEGORY_DELETE_FAILED))
    }
  }

  const parentOptions = useMemo(() => {
    const blocked = editing ? collectIds(editing) : []
    return flat
      .filter((item) => !blocked.includes(item.id))
      .map((item) => ({
        value: item.id,
        label: `${'— '.repeat(item.depth)}${item.name}`,
      }))
  }, [editing, flat])

  const columns: ColumnsType<FlatCategory> = [
    {
      title: MSG.CATEGORY_NAME,
      dataIndex: 'name',
      onCell: col('name'),
      render: (value: string, record) => (
        <span style={{ paddingLeft: record.depth * 20 }}>{value}</span>
      ),
    },
    {
      title: MSG.TEXT_5,
      key: 'depth',
      onCell: col('depth'),
      width: 100,
      render: (_, record) => (
        <Tag color={record.depth === 0 ? 'blue' : 'default'}>
          {record.depth === 0 ? MSG.TEXT_6 : MSG_TPL.LEVEL(record.depth + 1)}
        </Tag>
      ),
    },
    { title: MSG.SORT_2, dataIndex: 'sort', onCell: col('sort'), width: 100 },
    {
      title: MSG.CHILDREN,
      key: 'children',
      onCell: col('children'),
      width: 110,
      render: (_, record) => record.children.length,
    },
    {
      title: MSG.TEXT_7,
      key: 'actions',
      onCell: col('actions'),
      width: 180,
      render: (_, record) =>
        canWrite ? (
          <Space size={4}>
            <Button
              type="link"
              size="small"
              icon={<EditOutlined />}
              data-testid={`category_edit_btn_${record.id}`}
              onClick={() => openEdit(record)}
            >{MSG.EDIT_2}</Button>
            <ConfirmButton
              testId={`category_delete_btn_${record.id}`}
              confirmTestId={`category_delete_confirm_btn_${record.id}`}
              cancelTestId={`category_delete_cancel_btn_${record.id}`}
              type="link"
              size="small"
              danger
              icon={<DeleteOutlined />}
              title={MSG.CONFIRM_DELETE_CATEGORY}
              description={MSG.EXISTS_CHILDREN_OR_CANNOT_DELETE}
              okText={MSG.DELETE}
              onConfirm={() => void remove(record)}
            >{MSG.DELETE}</ConfirmButton>
          </Space>
        ) : (
          <span className="muted">{MSG.READONLY}</span>
        ),
    },
  ]

  return (
    <div
      data-page="category-list"
      data-loading={loading ? 'true' : 'false'}
      data-total={flat.length}
      data-error={error ? 'true' : 'false'}
    >
      <PageHeader
        title={MSG.CATEGORY_MANAGEMENT}
        subtitle={MSG.DELETE_CHILDREN_AND_REFERENCED}
        testId="category_title"
        extra={
          <Space>
            <Button
              icon={<ReloadOutlined />}
              loading={loading}
              data-testid="category_refresh_btn"
              onClick={() => void fetchCategories(true)}
            >{MSG.REFRESH}</Button>
            {canWrite ? (
              <Button
                type="primary"
                icon={<PlusOutlined />}
                data-testid="category_add_btn"
                onClick={openCreate}
              >{MSG.ADD_2}</Button>
            ) : null}
          </Space>
        }
      />

      {error ? (
        <ErrorState
          testId="category_error"
          text={error}
          onRetry={() => void fetchCategories()}
        />
      ) : null}

      <Card className="table-card">
        <div className="table-wrapper">
          
            <Table<FlatCategory> data-testid="category_table"
              rowKey="id"
              loading={loading}
              columns={columns}
              dataSource={flat}
              pagination={false}
              locale={{ emptyText: emptyNode('category_empty', MSG.EMPTY) }}
            />
          
        </div>
      </Card>

      <Modal
        open={modalOpen}
        title={editing ? MSG.EDIT : MSG.ADD_2}
        onCancel={closeModal}
        maskClosable={false}
        footer={[
          <Button key="cancel" data-testid="category_cancel_btn" onClick={closeModal}>{MSG.CANCEL}</Button>,
          <Button
            key="submit"
            type="primary"
            loading={submitting}
            data-testid="category_submit_btn"
            onClick={() => void submit()}
          >{MSG.SAVE}</Button>,
        ]}
      >
        
          <Form data-testid="category_modal" data-state={modalOpen ? 'open' : 'closed'} form={form} layout="vertical" requiredMark={false}>
            <Form.Item
              name="name"
              label={MSG.CATEGORY_NAME}
              rules={[
                { required: true, message: MSG.INPUT_CATEGORY_NAME },
                { max: 50, message: MSG.CATEGORY_NAME_MAX_LENGTH_50_CHARS },
              ]}
            >
              <Input
                maxLength={50}
                placeholder={MSG.EXAMPLE_TABLET}
                data-testid="category_name_input"
              />
            </Form.Item>
            <Form.Item name="parent_id" label={MSG.PARENT_CATEGORY}>
              <Select
                allowClear
                showSearch
                optionFilterProp="label"
                placeholder={MSG.PARENT_CATEGORY_2}
                options={parentOptions}
                data-testid="category_parent_select"
              />
            </Form.Item>
            <Form.Item name="sort" label={MSG.SORT} rules={[{ required: true }]}>
              <InputNumber
                min={0}
                max={99999}
                precision={0}
                style={{ width: '100%' }}
                data-testid="category_sort_input"
              />
            </Form.Item>
          </Form>
        
      </Modal>
    </div>
  )
}
