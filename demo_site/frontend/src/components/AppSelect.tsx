import { Select as AntSelect } from 'antd'
import type { SelectProps } from 'antd'
import type { ComponentType, ReactNode } from 'react'

type AnySelectProps = Record<string, unknown>

const AnySelect = AntSelect as unknown as ComponentType<AnySelectProps>

/**
 * AntD `Select` with stable anchors on the widget and on every option.
 *
 * The dropdown renders in a portal on `document.body`, so option anchors are the
 * only way to choose a value without matching on rendered Chinese copy.
 *
 * The anchor can be supplied either as `data-testid="..."` (kept for backwards
 * compatibility with existing pages) or `testId="..."`.
 */
export default function Select<ValueType = unknown>(props: SelectProps<ValueType>) {
  const { testId, ...rest } = props as SelectProps<ValueType> & { testId?: string }
  const anchor = testId ?? (rest as AnySelectProps)['data-testid']
  return (
    <AnySelect
      {...rest}
      data-testid={anchor}
      optionRender={(option: { value?: unknown; label?: ReactNode }) => (
        <span data-testid={`select_option_${String(option.value)}`}>{option.label}</span>
      )}
    />
  )
}
