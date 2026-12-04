"""接口服务实例与角色令牌。"""
import pytest

from api.auth_api import AuthApi
from api.category_api import CategoryApi
from api.coupon_api import CouponApi
from api.dashboard_api import DashboardApi
from api.order_api import OrderApi
from api.product_api import ProductApi
from api.test_api import TestApi
from api.user_api import UserApi
from common.base_api import BaseApi


def _make(cls, base_url, timeout, retries, backoff, token=None):
    return cls(
        base_url,
        timeout=timeout,
        retries=retries,
        backoff=backoff,
        token=token,
    )


@pytest.fixture()
def admin_client(api_base_url, api_timeout, api_retries, api_backoff, tokens):
    client = BaseApi(
        api_base_url,
        timeout=api_timeout,
        retries=api_retries,
        backoff=api_backoff,
        token=tokens["admin"]["access_token"],
    )
    yield client
    client.close()


@pytest.fixture()
def operator_client(api_base_url, api_timeout, api_retries, api_backoff, tokens):
    client = BaseApi(
        api_base_url,
        timeout=api_timeout,
        retries=api_retries,
        backoff=api_backoff,
        token=tokens["operator"]["access_token"],
    )
    yield client
    client.close()


@pytest.fixture()
def viewer_client(api_base_url, api_timeout, api_retries, api_backoff, tokens):
    client = BaseApi(
        api_base_url,
        timeout=api_timeout,
        retries=api_retries,
        backoff=api_backoff,
        token=tokens["viewer"]["access_token"],
    )
    yield client
    client.close()


@pytest.fixture()
def auth_api(api_base_url, api_timeout, api_retries, api_backoff):
    api = _make(AuthApi, api_base_url, api_timeout, api_retries, api_backoff)
    yield api
    api.close()


@pytest.fixture()
def user_api(api_base_url, api_timeout, api_retries, api_backoff, tokens):
    api = _make(
        UserApi, api_base_url, api_timeout, api_retries, api_backoff,
        token=tokens["admin"]["access_token"],
    )
    yield api
    api.close()


@pytest.fixture()
def product_api(api_base_url, api_timeout, api_retries, api_backoff, tokens):
    api = _make(
        ProductApi, api_base_url, api_timeout, api_retries, api_backoff,
        token=tokens["admin"]["access_token"],
    )
    yield api
    api.close()


@pytest.fixture()
def category_api(api_base_url, api_timeout, api_retries, api_backoff, tokens):
    api = _make(
        CategoryApi, api_base_url, api_timeout, api_retries, api_backoff,
        token=tokens["admin"]["access_token"],
    )
    yield api
    api.close()


@pytest.fixture()
def order_api(api_base_url, api_timeout, api_retries, api_backoff, tokens):
    api = _make(
        OrderApi, api_base_url, api_timeout, api_retries, api_backoff,
        token=tokens["admin"]["access_token"],
    )
    yield api
    api.close()


@pytest.fixture()
def coupon_api(api_base_url, api_timeout, api_retries, api_backoff, tokens):
    api = _make(
        CouponApi, api_base_url, api_timeout, api_retries, api_backoff,
        token=tokens["admin"]["access_token"],
    )
    yield api
    api.close()


@pytest.fixture()
def dashboard_api(api_base_url, api_timeout, api_retries, api_backoff, tokens):
    api = _make(
        DashboardApi, api_base_url, api_timeout, api_retries, api_backoff,
        token=tokens["admin"]["access_token"],
    )
    yield api
    api.close()



@pytest.fixture()
def test_api(api_base_url, api_timeout, test_token):
    api = TestApi(api_base_url, test_token=test_token, timeout=api_timeout)
    yield api
    api.close()
