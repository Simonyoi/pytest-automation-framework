# 用例矩阵

## 接口（93 条）

| 模块 | 条数 | 主要场景 |
|---|---|---|
| `test_auth.py` | 11 | 三角色登录、错误密码、禁用账号、字段校验、重复注册、refresh 轮换、logout、me |
| `test_users.py` | 8 | 分页、角色筛选、越界、404、重复邮箱、自我禁用、批量禁用、仅 ADMIN |
| `test_products.py` | 16 | 分页/筛选/排序、创建删除、重复 SKU、删除引用、字段校验、VIEWER 403 |
| `test_categories.py` | 5 | 分类树、增删改、父级循环、删除有商品的分类、VIEWER 403 |
| `test_orders.py` | 12 | 列表/筛选、状态流转、非法流转、退款权限、越权 ADMIN 订单、库存边界 |
| `test_coupons.py` | 8 | 有效/过期券、编码重复、面值校验、增删改、VIEWER 403 |
| `test_dashboard.py` | 1 | 看板数字与固定数据集一致 |
| `test_permissions.py` | 22 | 20 个写接口的 VIEWER 403，OPERATOR 用户管理/退款 403 |
| `test_contract.py` | 5 | 统一响应结构、分页字段、422 errors、404/405、请求 ID |
| `test_idempotency.py` | 1 | 同一 Idempotency-Key 重复提交 409 |
| `test_regressions.py` | 4 | 到期日当天可用、退款回滚库存、禁用后旧 token 401、金额按分计算 |

## Web UI（22 条）

| 模块 | 条数 | 主要场景 |
|---|---|---|
| `test_login.py` | 6 | 登录成功、密码错误、禁用、必填校验、未登录跳转 |
| `test_dashboard.py` | 1 | 四个指标卡、低库存表 |
| `test_products.py` | 3 | 列表、下架筛选、新增后删除 |
| `test_orders.py` | 3 | 列表、详情抽屉、ADMIN/OPERATOR 按钮差异 |
| `test_coupons.py` | 1 | 过期券红标 |
| `test_categories.py` | 2 | 分类表格、VIEWER 无写入口 |
| `test_users.py` | 2 | 全选/行复选框、确认框取消 |
| `test_permissions.py` | 3 | VIEWER 商品页只读、直连 `/users` 403、OPERATOR 订单操作 |
| `test_search_debounce.py` | 1 | 快速输入只触发一次商品查询 |

## 页面覆盖

| 页面 | 路由 | 覆盖点 |
|---|---|---|
| 登录 | `/login` | 表单、错误提示、跳转 |
| 看板 | `/dashboard` | 指标卡、低库存 |
| 商品 | `/products` | 列表、筛选、新增、删除、搜索 |
| 分类 | `/categories` | 列表、新增入口、只读 |
| 订单 | `/orders` | 列表、详情、退款入口 |
| 优惠券 | `/coupons` | 列表、过期状态 |
| 用户 | `/users` | 复选框、启停确认、权限 |

冒烟集由用例上的 `@pytest.mark.smoke` 标记，共 13 条。




