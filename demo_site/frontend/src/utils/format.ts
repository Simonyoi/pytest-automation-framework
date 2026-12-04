import dayjs from 'dayjs'
import type { Coupon, CouponType, OrderStatus, UserRole } from '../types'
import { COUPON_TYPE_LABELS } from '../types'
import { MSG_TPL } from '../constants/messages'

export function formatCurrency(cents: number | null | undefined): string {
  const value = (cents ?? 0) / 100
  return `¥${value.toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`
}

export function centsToYuan(cents: number): number {
  return Number((cents / 100).toFixed(2))
}

export function yuanToCents(yuan: number): number {
  return Math.round(Number(yuan) * 100)
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '-'
  return dayjs(value).format('YYYY-MM-DD HH:mm:ss')
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return '-'
  return dayjs(value).format('YYYY-MM-DD')
}

export const ROLE_COLORS: Record<UserRole, string> = {
  ADMIN: 'red',
  OPERATOR: 'blue',
  VIEWER: 'default',
  MEMBER: 'default',
}

export const ORDER_STATUS_COLORS: Record<OrderStatus, string> = {
  PENDING_PAID: 'gold',
  PAID: 'blue',
  SHIPPED: 'cyan',
  COMPLETED: 'green',
  REFUNDED: 'default',
}

export function couponValueText(coupon: Pick<Coupon, 'type' | 'value' | 'threshold'>): string {
  if (coupon.type === 'DISCOUNT') {
    return MSG_TPL.DISCOUNT_TEXT((coupon.value / 10).toFixed(1))
  }
  return MSG_TPL.FULL_REDUCTION_TEXT(formatCurrency(coupon.threshold), formatCurrency(coupon.value))
}

export function couponTypeText(type: CouponType): string {
  return COUPON_TYPE_LABELS[type]
}
