from __future__ import annotations

from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    PlainSerializer,
    field_validator,
    model_validator,
)

from .models import (
    CouponType,
    OrderStatus,
    ProductStatus,
    UserRole,
    UserStatus,
)
from .timeutils import api_datetime, to_naive_utc
from .validation import (
    COUPON_CODE_RE,
    SKU_RE,
    validate_password,
    validate_safe_text,
)

DataT = TypeVar("DataT")

# Every datetime we send out is timezone-aware (UTC offset included) so clients
# never have to guess whether a value is local time or UTC.
UtcDatetime = Annotated[
    datetime, PlainSerializer(api_datetime, return_type=str, when_used="json")
]


class ApiResponse(BaseModel, Generic[DataT]):
    code: int = 0
    message: str = "ok"
    data: DataT | None = None


class PaginatedData(BaseModel, Generic[DataT]):
    items: list[DataT]
    total: int
    page: int
    page_size: int


class MessageData(BaseModel):
    message: str


# ---------------------------------------------------------------------------
# Auth / users
# ---------------------------------------------------------------------------
class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    nickname: str
    role: UserRole
    status: UserStatus
    created_at: UtcDatetime


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    nickname: str
    role: UserRole = UserRole.VIEWER
    status: UserStatus = UserStatus.ACTIVE

    @field_validator("nickname")
    @classmethod
    def _check_nickname(cls, value: str) -> str:
        return validate_safe_text(value, "昵称", max_length=30)

    @field_validator("password")
    @classmethod
    def _check_password(cls, value: str) -> str:
        return validate_password(value)


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    nickname: str | None = None
    role: UserRole | None = None
    status: UserStatus | None = None

    @field_validator("nickname")
    @classmethod
    def _check_nickname(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_safe_text(value, "昵称", max_length=30)


class UserStatusUpdate(BaseModel):
    status: UserStatus


class PasswordResetRequest(BaseModel):
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _check_password(cls, value: str) -> str:
        return validate_password(value)


class BatchDisableRequest(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=200)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    nickname: str

    @field_validator("nickname")
    @classmethod
    def _check_nickname(cls, value: str) -> str:
        return validate_safe_text(value, "昵称", max_length=30)

    @field_validator("password")
    @classmethod
    def _check_password(cls, value: str) -> str:
        return validate_password(value)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=64)
    # Only validated when TEST_MODE is active; production ignores this field by design.
    code: str | None = Field(default=None, max_length=16)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10, max_length=4096)


class LogoutRequest(BaseModel):
    refresh_token: str | None = Field(default=None, max_length=4096)


class AuthData(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserOut


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------
class CategoryCreate(BaseModel):
    name: str
    parent_id: int | None = None
    sort: int = Field(default=0, ge=0, le=99999)

    @field_validator("name")
    @classmethod
    def _check_name(cls, value: str) -> str:
        return validate_safe_text(value, "分类名称", max_length=50)


class CategoryUpdate(BaseModel):
    name: str | None = None
    parent_id: int | None = None
    sort: int | None = Field(default=None, ge=0, le=99999)

    @field_validator("name")
    @classmethod
    def _check_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_safe_text(value, "分类名称", max_length=50)


class CategoryBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    parent_id: int | None
    sort: int
    children: list[CategoryOut] = Field(default_factory=list)


CategoryOut.model_rebuild()


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------
class ProductBase(BaseModel):
    name: str
    sku: str
    category_id: int = Field(gt=0)
    price: Annotated[int, Field(gt=0, le=100_000_000, strict=True)]
    stock: Annotated[int, Field(ge=0, le=1_000_000_000, strict=True)]
    status: ProductStatus = ProductStatus.ON_SALE
    image_url: str | None = None
    description: str | None = None

    @field_validator("name")
    @classmethod
    def _check_name(cls, value: str) -> str:
        return validate_safe_text(value, "商品名称", max_length=100)

    @field_validator("sku")
    @classmethod
    def _check_sku(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not SKU_RE.fullmatch(cleaned):
            raise ValueError("SKU 只能包含字母、数字、下划线或短横线，长度 3-50")
        return cleaned

    @field_validator("image_url")
    @classmethod
    def _check_image_url(cls, value: str | None) -> str | None:
        if value in (None, ""):
            return None
        if not value.startswith("/uploads/") or len(value) > 255:
            raise ValueError("图片地址必须为本地上传地址")
        return value

    @field_validator("description")
    @classmethod
    def _check_description(cls, value: str | None) -> str | None:
        if value in (None, ""):
            return None
        return validate_safe_text(value, "商品描述", max_length=500)


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: str | None = None
    sku: str | None = None
    category_id: int | None = Field(default=None, gt=0)
    price: Annotated[int | None, Field(default=None, gt=0, le=100_000_000, strict=True)]
    stock: Annotated[int | None, Field(default=None, ge=0, le=1_000_000_000, strict=True)]
    status: ProductStatus | None = None
    image_url: str | None = None
    description: str | None = None

    @field_validator("name")
    @classmethod
    def _check_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_safe_text(value, "商品名称", max_length=100)

    @field_validator("sku")
    @classmethod
    def _check_sku(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if not SKU_RE.fullmatch(cleaned):
            raise ValueError("SKU 只能包含字母、数字、下划线或短横线，长度 3-50")
        return cleaned

    @field_validator("image_url")
    @classmethod
    def _check_image_url(cls, value: str | None) -> str | None:
        if value in (None, ""):
            return None
        if not value.startswith("/uploads/") or len(value) > 255:
            raise ValueError("图片地址必须为本地上传地址")
        return value

    @field_validator("description")
    @classmethod
    def _check_description(cls, value: str | None) -> str | None:
        if value in (None, ""):
            return None
        return validate_safe_text(value, "商品描述", max_length=500)


class ProductStatusUpdate(BaseModel):
    status: ProductStatus


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sku: str
    category_id: int
    category_name: str | None = None
    price: int
    stock: int
    status: ProductStatus
    image_url: str | None
    description: str | None
    created_at: UtcDatetime


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------
class OrderItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: Annotated[int, Field(gt=0, le=999, strict=True)]


class OrderCreate(BaseModel):
    user_id: int | None = Field(default=None, gt=0)
    items: list[OrderItemCreate] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def _unique_products(self) -> OrderCreate:
        product_ids = [item.product_id for item in self.items]
        if len(product_ids) != len(set(product_ids)):
            raise ValueError("同一订单内商品不能重复")
        return self


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class OrderRefundRequest(BaseModel):
    reason: str | None = None

    @field_validator("reason")
    @classmethod
    def _check_reason(cls, value: str | None) -> str | None:
        if value in (None, ""):
            return None
        return validate_safe_text(value, "退款原因", max_length=200)


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str | None = None
    product_sku: str | None = None
    quantity: int
    unit_price: int


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_no: str
    user_id: int
    user_email: str | None = None
    user_nickname: str | None = None
    total_amount: int
    status: OrderStatus
    refund_reason: str | None = None
    created_at: UtcDatetime
    items: list[OrderItemOut] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Coupons
# ---------------------------------------------------------------------------
class CouponBase(BaseModel):
    code: str
    type: CouponType
    threshold: Annotated[int, Field(ge=0, le=100_000_000, strict=True)]
    value: Annotated[int, Field(gt=0, le=100_000_000, strict=True)]
    expire_at: datetime
    enabled: bool = True

    @field_validator("code")
    @classmethod
    def _check_code(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not COUPON_CODE_RE.fullmatch(cleaned):
            raise ValueError("优惠券编码只能包含字母、数字、下划线或短横线，长度 3-32")
        return cleaned

    @field_validator("expire_at")
    @classmethod
    def _check_expire(cls, value: datetime) -> datetime:
        return to_naive_utc(value)

    @model_validator(mode="after")
    def _check_value(self) -> CouponBase:
        if self.type == CouponType.DISCOUNT and not (1 <= self.value <= 99):
            raise ValueError("折扣券面值必须为 1-99（表示折扣百分比）")
        if self.type == CouponType.FULL_REDUCTION and self.value >= self.threshold:
            raise ValueError("满减券面值必须小于使用门槛")
        return self


class CouponCreate(CouponBase):
    pass


class CouponUpdate(BaseModel):
    code: str | None = None
    type: CouponType | None = None
    threshold: Annotated[int | None, Field(default=None, ge=0, le=100_000_000, strict=True)]
    value: Annotated[int | None, Field(default=None, gt=0, le=100_000_000, strict=True)]
    expire_at: datetime | None = None
    enabled: bool | None = None

    @field_validator("code")
    @classmethod
    def _check_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if not COUPON_CODE_RE.fullmatch(cleaned):
            raise ValueError("优惠券编码只能包含字母、数字、下划线或短横线，长度 3-32")
        return cleaned

    @field_validator("expire_at")
    @classmethod
    def _check_expire(cls, value: datetime | None) -> datetime | None:
        return to_naive_utc(value) if value is not None else None


class CouponStatusUpdate(BaseModel):
    enabled: bool


class CouponOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    type: CouponType
    threshold: int
    value: int
    expire_at: UtcDatetime
    enabled: bool
    is_expired: bool = False
    usable: bool = False
    created_at: UtcDatetime


# ---------------------------------------------------------------------------
# Dashboard / upload
# ---------------------------------------------------------------------------
class DashboardSummary(BaseModel):
    today_order_count: int
    today_gmv: int
    total_products: int
    low_stock_count: int
    low_stock_threshold: int
    low_stock_products: list[ProductOut]
    generated_at: UtcDatetime


class UploadedFile(BaseModel):
    filename: str
    url: str
    size: int
    content_type: str


class DeleteResult(BaseModel):
    id: int
    deleted: bool = True
