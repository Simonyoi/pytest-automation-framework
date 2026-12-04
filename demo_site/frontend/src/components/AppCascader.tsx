import { Cascader } from 'antd'
import type { CascaderProps } from 'antd/es/cascader'
import type { ComponentType, ReactNode } from 'react'

type AnyCascaderProps = Record<string, unknown>

const AnyCascader = Cascader as unknown as ComponentType<AnyCascaderProps>

/**
 * AntD `Cascader` with stable anchors on every option.
 *
 * The panel is portalled to `document.body`; without option anchors a test has
 * to click menu items by Chinese label.
 */
export default function AppCascader(props: CascaderProps) {
  const { testId, ...rest } = props as CascaderProps & { testId?: string }
  const anchor = testId ?? (rest as AnyCascaderProps)['data-testid']
  return (
    <AnyCascader
      {...rest}
      data-testid={anchor}
      optionRender={(option: { value?: unknown; label?: ReactNode }) => (
        <span data-testid={`cascader_option_${String(option.value)}`}>{option.label}</span>
      )}
    />
  )
}
