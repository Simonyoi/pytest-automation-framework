import { Button, Popconfirm } from 'antd'
import type { ButtonProps } from 'antd'
import type { ReactNode } from 'react'
import { MSG } from '../constants/messages'

interface ConfirmButtonProps extends Omit<ButtonProps, 'onClick' | 'title'> {
  /** Anchor for the trigger button, e.g. `product_delete_btn_3`. */
  testId: string
  /** Anchor for the confirm button, e.g. `product_delete_confirm_btn_3`. */
  confirmTestId: string
  /** Anchor for the cancel button, e.g. `product_delete_cancel_btn_3`. */
  cancelTestId: string
  title: ReactNode
  description?: ReactNode
  okText?: string
  cancelText?: string
  onConfirm: () => void
  children: ReactNode
}

/**
 * Destructive action button with an observable confirmation popover.
 *
 * `okText` / `cancelText` are ReactNodes so each button can carry its own
 * data-testid — matching on the words MSG.CONFIRM/MSG.CANCEL is forbidden.
 */
export default function ConfirmButton({
  testId,
  confirmTestId,
  cancelTestId,
  title,
  description,
  okText = MSG.CONFIRM,
  cancelText = MSG.CANCEL,
  onConfirm,
  children,
  ...buttonProps
}: ConfirmButtonProps) {
  return (
    <Popconfirm
      title={title}
      description={description}
      okText={<span data-testid={confirmTestId}>{okText}</span>}
      cancelText={<span data-testid={cancelTestId}>{cancelText}</span>}
      onConfirm={onConfirm}
    >
      <Button {...(buttonProps as ButtonProps)} data-testid={testId}>
        {children}
      </Button>
    </Popconfirm>
  )
}
