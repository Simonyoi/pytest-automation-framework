# 测试设计

## 为什么这样分层

接口和 UI 的失败原因通常不一样：接口多半是参数、权限或状态机，UI 多半是定位、等待或渲染。把两者放在同一层会让排查变慢，所以按方向拆成 `api/` 和 `pages/`，用例层只保留场景。

`api/` 里的方法只做一件事：拼请求。断言放在用例里，同一个接口可以被不同场景复用。`pages/` 同理，页面对象只暴露操作和读取，不写“应该等于多少”。

## fixture 的作用域

| 作用域 | 内容 | 原因 |
|---|---|---|
| session | 配置、服务探测、数据重置、三个角色的 token | 只做一次，避免每条用例重复登录 |
| function | 接口客户端、Selenium driver | 用例之间不共享 cookie、localStorage 和连接 |
| session | 数据集探测 | 数据规模变化时用例不用改 id |

`backend_ready` 在会话开始时等待 `http://127.0.0.1:8001/api/v1/health`，然后调 `/_test/reset`。如果服务没起，会在 15 秒内退出并提示启动命令，不会让 100 多条用例全部报 setup 错误。

## 数据准备

用例需要的订单、商品等数据尽量通过接口创建，不依赖执行顺序。创建时用 `uuid` 生成唯一的 SKU 或券码，测完在 `finally` 里删除；删不掉的（例如被订单引用的商品）就留给会话结束后的重置。

UI 用例开始前会再 reset 一次。原因是接口用例可能退款、改库存、加订单，页面上的总数和状态会变，UI 断言就不稳定了。

## 登录态注入

每条 UI 用例都点一遍登录表单大概要 1–2 秒。这里改成：

1. `POST /auth/login` 拿 `access_token`、`refresh_token`、`user`；
2. 打开 `/login`，把会话写进 localStorage 的 `ecommerce-admin-auth`；
3. 直接进 `/dashboard`，等 `[data-page="dashboard"][data-loading="false"]`。

只有 `test_login.py` 走真实表单，其余用例复用注入的会话。登录相关的异常（密码错误、禁用、必填）仍然覆盖。

## 定位与等待

- 页面根：`[data-page="..."]`
- 就绪：`[data-page="..."][data-loading="false"]`
- 操作元素：`[data-testid="..."]`
- 表格行：`tr[data-row-key="..."]`，列：`td[data-col="..."]`
- 提示：`[data-testid="toast"][data-type="success"]`

等待统一走 `WebDriverWait`，没有 `time.sleep`。只有搜索防抖那条用例需要等一个固定的观察窗口，因为要统计请求次数，而不是等某个元素。

AntD 的细节：

- Select / Cascader 的选项在 body 的 Portal 里，先点开再点 `select_option_{value}` 或 `cascader_option_{id}`。
- 弹窗关闭后 DOM 仍在，开合用容器的 `data-state` 判断。
- InputNumber 是受控组件，`clear()` 后逐字符输入会被重新格式化，所以用 Ctrl+A 覆盖。
- 复选框的原生 input 被 label 遮住，直接 click 会点到 label，改用 JS 点 input。

## 接口断言

所有接口返回 `{code, message, data}`，成功时 `code=0`。`BaseApi.envelope()` 校验状态码和 `code`，`data()` 取业务数据，`error()` 校验错误码、文案，以及 422 的 `data.errors`。

错误用例不只看状态码，还会看 `message` 里的关键字。比如删除被引用的商品返回 409，文案里要出现“订单引用”；禁用账号的旧 token 返回 401，文案里要出现“账号已被禁用”。

## 覆盖范围

业务接口的正常、异常和权限分支都有对应用例；`/_test/*` 只用于数据重置，不算业务接口。具体映射见 `docs/test-matrix.md`，接口覆盖率由 common/coverage.py 在会话结束时统计，报告写在 eports/api-coverage.md。

