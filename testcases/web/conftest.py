"""浏览器、登录态与失败截图。"""
import json
import os
import shutil
import time

import allure
import pytest
import requests
from selenium import webdriver
from selenium.webdriver.common.by import By

from common.base_api import BaseApi
from common.logger import get_logger
from config.read_config import config

logger = get_logger("web")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Selenium Manager 的驱动缓存 / 浏览器 profile / 临时目录都放项目内
os.environ.setdefault("SE_CACHE_PATH", os.path.join(BASE_DIR, ".cache", "selenium"))
PROFILE_ROOT = os.path.join(BASE_DIR, ".cache", "browser_profile")
TEMP_ROOT = os.path.join(BASE_DIR, ".cache", "tmp")
os.makedirs(TEMP_ROOT, exist_ok=True)
os.environ["TEMP"] = TEMP_ROOT
os.environ["TMP"] = TEMP_ROOT

BROWSER_ARGS = [
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-extensions",
    "--disable-sync",
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--no-sandbox",
]


def _env_bool(name, default):
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _build_options(browser, headless):
    options = webdriver.ChromeOptions() if browser == "chrome" else webdriver.EdgeOptions()
    for arg in BROWSER_ARGS:
        options.add_argument(arg)
    if headless:
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1920,1080")
    profile_dir = os.path.join(PROFILE_ROOT, f"{browser}-{os.getpid()}")
    os.makedirs(profile_dir, exist_ok=True)
    options.add_argument(f"--user-data-dir={profile_dir}")
    return options


@pytest.fixture(scope="session", autouse=True)
def frontend_ready(web_base_url):
    """前端必须可访问；不可用时给出明确提示而不是 30 秒超时。"""
    deadline = time.time() + 30
    last = None
    while time.time() < deadline:
        try:
            resp = requests.get(web_base_url, timeout=2)
            if resp.status_code < 500:
                return
        except requests.RequestException as exc:
            last = exc
        time.sleep(0.5)
    pytest.exit(
        f"前端不可用: {web_base_url}（{last}）。请先启动：cd frontend && npm run dev",
        returncode=2,
    )


@pytest.fixture(scope="session", autouse=True)
def reset_before_web(api_base_url, api_timeout, test_token, backend_ready):
    """接口用例可能修改过数据，跑 UI 前再重置一次固定数据集。"""
    resp = requests.post(
        f"{api_base_url}/_test/reset",
        headers={"X-Test-Token": test_token},
        timeout=api_timeout,
    )
    assert resp.status_code == 200, f"重置数据集失败: {resp.status_code} {resp.text[:300]}"
    return resp.json()["data"]


@pytest.fixture(scope="session", autouse=True)
def _cleanup_browser_profile():
    yield
    for name in ("chrome", "edge"):
        shutil.rmtree(os.path.join(PROFILE_ROOT, f"{name}-{os.getpid()}"), ignore_errors=True)


@pytest.fixture(scope="function")
def driver(web_base_url):
    browser = os.getenv("WEB_BROWSER", "").strip().lower() or config.get(
        "web", "browser", default="edge"
    ).lower()
    headless = _env_bool("WEB_HEADLESS", config.get("web", "headless", default=False))
    logger.info("启动浏览器 browser=%s headless=%s", browser, headless)

    options = _build_options(browser, headless)
    drv = webdriver.Chrome(options=options) if browser == "chrome" else webdriver.Edge(options=options)

    try:
        if not headless:
            drv.maximize_window()
        # 每条用例从干净状态开始：清掉上一条用例留下的登录态
        drv.get(web_base_url)
        drv.execute_script("window.localStorage.clear(); window.sessionStorage.clear();")
        drv.delete_all_cookies()
        drv.get(f"{web_base_url}/login")
        yield drv
    finally:
        drv.quit()
        logger.info("浏览器已关闭")


def _inject_login(driver, base_url, auth_data):
    """把 API 登录得到的会话写入 localStorage，再进看板。"""
    driver.get(f"{base_url}/login")
    state = {
        "state": {
            "accessToken": auth_data["access_token"],
            "refreshToken": auth_data["refresh_token"],
            "user": auth_data["user"],
        },
        "version": 0,
    }
    driver.execute_script(
        "window.localStorage.setItem('ecommerce-admin-auth', arguments[0]);",
        json.dumps(state, ensure_ascii=False),
    )
    driver.get(f"{base_url}/dashboard")
    try:
        WebPageReady(driver).wait_page_ready("dashboard", timeout=15)
    except Exception:
        # 个别机器上 localStorage 与 SPA 首帧有竞态：刷新一次即可
        driver.refresh()
        WebPageReady(driver).wait_page_ready("dashboard", timeout=15)


class WebPageReady:
    """轻量就绪等待，供登录注入后使用（避免再实例化具体页面对象）。"""

    def __init__(self, driver):
        self.driver = driver

    def wait_page_ready(self, page, timeout=10):
        from selenium.webdriver.support.ui import WebDriverWait

        WebDriverWait(self.driver, timeout).until(
            lambda d: d.find_element(
                By.CSS_SELECTOR, f'[data-page="{page}"][data-loading="false"]'
            )
        )


@pytest.fixture()
def admin_client(api_base_url, api_timeout, tokens):
    """UI 用例做数据断言/清理时用的 API 客户端（避免用文本定位表格）。"""
    client = BaseApi(api_base_url, timeout=api_timeout, token=tokens["admin"]["access_token"])
    yield client
    client.close()


@pytest.fixture()
def admin_driver(driver, tokens, web_base_url):
    _inject_login(driver, web_base_url, tokens["admin"])
    return driver


@pytest.fixture()
def operator_driver(driver, tokens, web_base_url):
    _inject_login(driver, web_base_url, tokens["operator"])
    return driver


@pytest.fixture()
def viewer_driver(driver, tokens, web_base_url):
    _inject_login(driver, web_base_url, tokens["viewer"])
    return driver


def _safe_name(text):
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in text)[:80]


def _stamp():
    return time.strftime("%H%M%S")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """用例失败时自动截图并附加到 Allure（setup/call 均覆盖）。"""
    outcome = yield
    report = outcome.get_result()
    if report.when not in ("setup", "call") or not report.failed:
        return

    drv = (getattr(item, "funcargs", None) or {}).get("driver")
    if drv is None:
        return

    shot_dir = os.path.join(BASE_DIR, "screenshots")
    path = os.path.join(shot_dir, f"{_safe_name(item.name)}_{_stamp()}.png")
    try:
        os.makedirs(shot_dir, exist_ok=True)
        drv.save_screenshot(path)
        allure.attach.file(path, name="失败截图", attachment_type=allure.attachment_type.PNG)
        logger.info("失败截图已保存: %s", path)
    except Exception as e:  # 截图失败不影响用例结果
        logger.warning("失败截图保存失败: %s", e)


