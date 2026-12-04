"""Fixed, user-facing API messages.

The frontend mirrors success texts in ``src/constants/messages.ts``.  Tests may
assert these exact strings, therefore do not reword casually.
"""

OK = "ok"

# Authentication
AUTH_LOGIN_SUCCESS = "登录成功"
AUTH_REGISTER_SUCCESS = "注册成功"
AUTH_LOGOUT_SUCCESS = "已退出登录"
AUTH_INVALID_CREDENTIALS = "邮箱或密码错误"
AUTH_ACCOUNT_DISABLED = "账号已被禁用，请联系管理员"
AUTH_UNAUTHORIZED = "未登录或登录已过期"
AUTH_FORBIDDEN = "无权限执行此操作"
AUTH_TOKEN_INVALID = "登录凭证无效，请重新登录"
AUTH_SESSION_REVOKED = "登录状态已失效，请重新登录"
AUTH_REFRESH_INVALID = "刷新凭证无效或已过期"
AUTH_EMAIL_EXISTS = "该邮箱已被注册"
AUTH_VERIFICATION_CODE_INVALID = "验证码错误"

# Users
USER_CREATED = "用户创建成功"
USER_UPDATED = "用户更新成功"
USER_STATUS_UPDATED = "用户状态更新成功"
USER_PASSWORD_RESET = "密码重置成功"
USER_BATCH_DISABLED = "批量禁用完成"
USER_NOT_FOUND = "用户不存在"
USER_SELF_DISABLE_FORBIDDEN = "不能禁用或降级自己的账号"
USER_LAST_ADMIN = "系统至少需要保留一个启用状态的 ADMIN 账号"

# Generic
VALIDATION_ERROR = "参数校验失败"
NOT_FOUND = "资源不存在"
CONFLICT = "数据冲突，请稍后重试"
DUPLICATE_SUBMIT = "请勿重复提交"
IDEMPOTENCY_KEY_INVALID = "Idempotency-Key 长度必须为 8-128 个字符"
INTERNAL_ERROR = "服务器内部错误"
DATABASE_CONFLICT = "数据冲突，请检查唯一字段"
METHOD_NOT_ALLOWED = "请求方法不允许"
DATE_RANGE_INVALID = "开始日期不能晚于结束日期"

# Categories
CATEGORY_CREATED = "分类创建成功"
CATEGORY_UPDATED = "分类更新成功"
CATEGORY_DELETED = "分类删除成功"
CATEGORY_NOT_FOUND = "分类不存在"
CATEGORY_HAS_PRODUCTS = "分类下存在商品，无法删除"
CATEGORY_PARENT_INVALID = "上级分类不合法"
CATEGORY_HAS_CHILDREN = "分类下存在子分类，无法删除"

# Products
PRODUCT_CREATED = "商品创建成功"
PRODUCT_UPDATED = "商品更新成功"
PRODUCT_DELETED = "商品删除成功"
PRODUCT_STATUS_UPDATED = "商品状态更新成功"
PRODUCT_NOT_FOUND = "商品不存在"
PRODUCT_SKU_EXISTS = "SKU 已存在"
PRODUCT_REFERENCED = "该商品已被订单引用，无法删除"
PRODUCT_STOCK_INSUFFICIENT = "商品库存不足"
PRODUCT_OFF_SALE = "商品已下架，无法下单"
PRODUCT_IMAGE_INVALID = "图片格式不支持或超过 2MB"
PRODUCT_IMAGE_UPLOADED = "图片上传成功"
PRODUCT_CATEGORY_NOT_FOUND = "商品分类不存在"

# Orders
ORDER_CREATED = "订单创建成功"
ORDER_STATUS_UPDATED = "订单状态更新成功"
ORDER_REFUNDED = "退款成功"
ORDER_NOT_FOUND = "订单不存在"
ORDER_NO_EXISTS = "订单号已存在"
ORDER_INVALID_TRANSITION = "非法的订单状态流转"
ORDER_ALREADY_REFUNDED = "订单已退款，请勿重复操作"
ORDER_STATUS_UNCHANGED = "订单已处于该状态"
ORDER_STATE_CONFLICT = "订单状态已被其他操作修改，请刷新后重试"
ORDER_NO_INVALID = "订单号只能包含字母、数字、下划线或短横线"
ORDER_CUSTOMER_NOT_FOUND = "下单用户不存在"
ORDER_CUSTOMER_DISABLED = "下单用户已被禁用"
ORDER_USER_OVERRIDE_FORBIDDEN = "只有管理员可以替其他用户下单"
ORDER_REFUND_ADMIN_ONLY = "退款操作仅限管理员执行"
ORDER_OWNER_ADMIN_FORBIDDEN = "无权操作管理员账号的订单"

# Coupons
COUPON_CREATED = "优惠券创建成功"
COUPON_UPDATED = "优惠券更新成功"
COUPON_DELETED = "优惠券删除成功"
COUPON_STATUS_UPDATED = "优惠券状态更新成功"
COUPON_NOT_FOUND = "优惠券不存在"
COUPON_CODE_EXISTS = "优惠券编码已存在"
COUPON_DISCOUNT_VALUE_INVALID = "折扣券面值必须为 1-99（表示折扣百分比）"
COUPON_FULL_REDUCTION_VALUE_INVALID = "满减券面值必须小于使用门槛"

# Dashboard
DASHBOARD_LOADED = "看板数据加载成功"

# Test-only endpoints (mounted only when ENABLE_TEST_API=true)
TEST_RESET_DONE = "测试数据已重置"
TEST_TOKEN_INVALID = "测试令牌无效"
