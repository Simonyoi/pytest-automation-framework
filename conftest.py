"""全局配置、服务探测与数据集重置。"""
import os
import time

import pytest
import requests

from common import coverage
from common.logger import get_logger
from config.read_config import config

logger = get_logger("test")


def _get(*keys, default=None, env=None):
    """配置读取：环境变量优先，便于 CI 覆盖。"""
    if env and os.getenv(env):
        return os.getenv(env)
    return config.get(*keys, default=default)


def _wait_for(url, timeout=30):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            resp = requests.get(url, timeout=2)
            if resp.status_code < 500:
                return resp
        except requests.RequestException as exc:  # 服务还没起来
            last = exc
        time.sleep(0.5)
    raise RuntimeError(f"服务不可用: {url}（最后错误: {last}）")


@pytest.fixture(scope="session")
def logger_fixture():
    return logger


@pytest.fixture(scope="session")
def api_base_url():
    return _get("api", "base_url", env="AUTOTEST_API_BASE_URL")


@pytest.fixture(scope="session")
def web_base_url():
    return _get("web", "base_url", env="AUTOTEST_WEB_BASE_URL")


@pytest.fixture(scope="session")
def api_timeout():
    return int(_get("api", "timeout", default=10))


@pytest.fixture(scope="session")
def api_retries():
    return int(_get("api", "retries", default=0))


@pytest.fixture(scope="session")
def api_backoff():
    return int(_get("api", "backoff", default=1))


@pytest.fixture(scope="session")
def test_token():
    return _get("api", "test_token", default="e2e-token")


@pytest.fixture(scope="session")
def accounts():
    return config.get("web", "account")


def _login(api_base_url, timeout, email, password):
    resp = requests.post(
        f"{api_base_url}/auth/login",
        json={"email": email, "password": password},
        timeout=timeout,
    )
    assert resp.status_code == 200, f"登录失败 {email}: {resp.status_code} {resp.text[:300]}"
    coverage.record("POST", "/auth/login")
    return resp.json()["data"]


@pytest.fixture(scope="session", autouse=True)
def backend_ready(api_base_url, api_timeout, test_token):
    """等待后端可用，并把数据重置到固定数据集。

    没有这一步，写用例会互相污染；重置后 4 用户 / 3 分类 / 10 商品 / 5 订单 / 2 券。
    """
    try:
        _wait_for(f"{api_base_url}/health", timeout=15)
    except RuntimeError as exc:
        pytest.exit(
            f"{exc}\n\n"
            "测试服务没有启动。任选一种方式：\n"
            "  1) 一键启动并运行：  python tools/run.py\n"
            "  2) 手动启动（README 方式 B）：\n"
            "       cd demo_site/backend && $env:ENVIRONMENT='test'; $env:ENABLE_TEST_API='true'; $env:TEST_TOKEN='e2e-token'\n"
            "       .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8001\n"
            "       cd demo_site/frontend && $env:VITE_PROXY_TARGET='http://127.0.0.1:8001'; npx vite --port 5174\n"
            f"  3) 或把 AUTOTEST_API_BASE_URL 指向已启动的测试后端（当前指向 {api_base_url}）",
            returncode=2,
        )

    resp = requests.post(
        f"{api_base_url}/_test/reset",
        headers={"X-Test-Token": test_token},
        timeout=api_timeout,
    )
    if resp.status_code == 404:
        pytest.exit(
            "后端未启用测试接口。请用测试环境启动：\n"
            "  $env:ENVIRONMENT='test'; $env:ENABLE_TEST_API='true'; $env:TEST_TOKEN='e2e-token'\n"
            "  cd demo_site/backend; .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8001",
            returncode=2,
        )
    assert resp.status_code == 200, f"重置数据集失败: {resp.status_code} {resp.text[:300]}"
    summary = resp.json()["data"]
    logger.info("数据集已重置: %s", summary)
    return summary


@pytest.fixture(scope="session")
def tokens(api_base_url, api_timeout, backend_ready, accounts):
    """三个角色的登录结果（access/refresh/user），供接口与 UI 复用。"""
    return {
        role: _login(api_base_url, api_timeout, accounts[role]["email"], accounts[role]["password"])
        for role in ("admin", "operator", "viewer")
    }


def pytest_sessionfinish(session, exitstatus):
    base_url = os.getenv("AUTOTEST_API_BASE_URL") or config.get("api", "base_url")
    result = coverage.write_report(base_url)
    minimum = os.getenv("API_COVERAGE_MIN")
    if result and minimum and result["percent"] < float(minimum):
        print(f"接口覆盖率低于阈值 {minimum}%: {result['percent']}%")
        session.exitstatus = 1
