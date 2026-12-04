import { MSG } from '../constants/messages'

export type UserRole = 'ADMIN' | 'OPERATOR' | 'VIEWER' | 'MEMBER'
export type UserStatus = 'ACTIVE' | 'DISABLED'
export type ProductStatus = 'ON_SALE' | 'OFF_SALE'
export type OrderStatus =
  | 'PENDING_PAID'
  | 'PAID'
  | 'SHIPPED'
  | 'COMPLETED'
  | 'REFUNDED'
export type CouponType = 'FULL_REDUCTION' | 'DISCOUNT'

export interface User {
  id: number
  email: string
  nickname: string
  role: UserRole
  status: UserStatus
  created_at: string
}

export interface Category {
  id: number
  name: string
  parent_id: number | null
  sort: number
  children: Category[]
}

export interface Product {
  id: number
  name: string
  sku: string
  category_id: number
  category_name: string | null
  price: number
  stock: number
  status: ProductStatus
  image_url: string | null
  description: string | null
  created_at: string
}

export interface OrderItem {
  id: number
  product_id: number
  product_name: string | null
  product_sku: string | null
  quantity: number
  unit_price: number
}

export interface Order {
  id: number
  order_no: string
  user_id: number
  user_email: string | null
  user_nickname: string | null
  total_amount: number
  status: OrderStatus
  created_at: string
  items: OrderItem[]
}

export interface Coupon {
  id: number
  code: string
  type: CouponType
  threshold: number
  value: number
  expire_at: string
  enabled: boolean
  /** Server-computed: usable through the whole expiry day (UTC+8). */
  is_expired: boolean
  /** Server-computed: enabled && !is_expired. */
  usable: boolean
  created_at: string
}

export interface DashboardSummary {
  today_order_count: number
  today_gmv: number
  total_products: number
  low_stock_count: number
  low_stock_threshold: number
  low_stock_products: Product[]
  generated_at: string
}

export interface UploadedFile {
  filename: string
  url: string
  size: number
  content_type: string
}

export interface ApiResponse<T> {
  code: number
  message: string
  data: T
}

export interface Paginated<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface AuthData {
  access_token: string
  refresh_token: string
  token_type: 'bearer'
  expires_in: number
  user: User
}

export const ROLE_LABELS: Record<UserRole, string> = {
  ADMIN: MSG.ADMIN,
  OPERATOR: MSG.TEXT_33,
  VIEWER: MSG.READONLY,
  MEMBER: MSG.MEMBER,
}

export const USER_STATUS_LABELS: Record<UserStatus, string> = {
  ACTIVE: MSG.ENABLED,
  DISABLED: MSG.DISABLED,
}

export const PRODUCT_STATUS_LABELS: Record<ProductStatus, string> = {
  ON_SALE: MSG.TEXT_34,
  OFF_SALE: MSG.TEXT_29,
}

export const ORDER_STATUS_LABELS: Record<OrderStatus, string> = {
  PENDING_PAID: MSG.TEXT_35,
  PAID: MSG.TEXT_36,
  SHIPPED: MSG.SHIP_2,
  COMPLETED: MSG.COMPLETE_2,
  REFUNDED: MSG.REFUND_2,
}

export const COUPON_TYPE_LABELS: Record<CouponType, string> = {
  FULL_REDUCTION: MSG.FULL_REDUCTION,
  DISCOUNT: MSG.DISCOUNT,
}
