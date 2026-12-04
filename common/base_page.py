"""Selenium 页面基类：显式等待和项目常用操作。"""
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from common.logger import get_logger


class BasePage:
    def __init__(self, driver, timeout=10):
        self.driver = driver
        self.timeout = timeout
        self.logger = get_logger("web")

    def find(self, locator):
        return self.driver.find_element(*locator)

    def wait_visible(self, locator, timeout=None):
        return WebDriverWait(self.driver, timeout or self.timeout).until(
            EC.visibility_of_element_located(locator)
        )

    def wait_present(self, locator, timeout=None):
        return WebDriverWait(self.driver, timeout or self.timeout).until(
            EC.presence_of_element_located(locator)
        )

    def count(self, locator):
        return len(self.driver.find_elements(*locator))

    def click(self, locator):
        self.logger.info("点击元素 %s", locator)
        self.wait_visible(locator).click()

    def input(self, locator, text):
        """AntD 的 InputNumber 是受控组件，clear() 后逐字符输入会被重新格式化，
        所以用 Ctrl+A 覆盖再按 Tab 触发失焦。"""
        from selenium.webdriver.common.keys import Keys

        self.logger.info("输入 %s -> %s", locator, text)
        el = self.wait_visible(locator)
        el.click()
        el.send_keys(Keys.CONTROL, "a")
        el.send_keys(text)
        el.send_keys(Keys.TAB)

    def get_text(self, locator):
        return self.wait_visible(locator).text

    def is_displayed(self, locator):
        try:
            return self.find(locator).is_displayed()
        except Exception:
            return False

    def wait_until(self, condition, timeout=None):
        return WebDriverWait(self.driver, timeout or self.timeout).until(condition)

    @staticmethod
    def by_testid(testid):
        return By.CSS_SELECTOR, f'[data-testid="{testid}"]'

    @staticmethod
    def by_page(page):
        return By.CSS_SELECTOR, f'[data-page="{page}"]'

    def click_testid(self, testid):
        self.click(self.by_testid(testid))

    def input_testid(self, testid, text):
        self.input(self.by_testid(testid), text)

    def text_testid(self, testid):
        return self.get_text(self.by_testid(testid))

    def wait_page_ready(self, page, timeout=None):
        locator = (By.CSS_SELECTOR, f'[data-page="{page}"][data-loading="false"]')
        return self.wait_present(locator, timeout)

    def select_option(self, select_testid, value):
        """AntD Select 的选项渲染在 body 的 Portal 里，点开后再点选项。"""
        self.click_testid(select_testid)
        self.click_testid(f"select_option_{value}")

    def wait_toast(self, kind="success", text=None, timeout=None):
        """页面可能同时存在多条同类型 toast，按文案匹配才不会拿错。"""
        locator = (By.CSS_SELECTOR, f'[data-testid="toast"][data-type="{kind}"]')
        wait = WebDriverWait(self.driver, timeout or self.timeout)

        def _match(d):
            elements = [el for el in d.find_elements(*locator) if el.is_displayed()]
            if text is None:
                return elements[0] if elements else False
            for element in elements:
                if text in element.text:
                    return element
            return False

        return wait.until(_match)

    def confirm(self, trigger_testid, confirm_testid=None):
        self.click_testid(trigger_testid)
        target = confirm_testid or trigger_testid.replace("_btn", "_confirm_btn")
        self.click_testid(target)

    @staticmethod
    def row(page_testid, row_id):
        return By.CSS_SELECTOR, f'[data-testid="{page_testid}"] tr[data-row-key="{row_id}"]'

    @staticmethod
    def cell(page_testid, row_id, field):
        return (
            By.CSS_SELECTOR,
            f'[data-testid="{page_testid}"] tr[data-row-key="{row_id}"] td[data-col="{field}"]',
        )

    def cell_text(self, page_testid, row_id, field):
        return self.get_text(self.cell(page_testid, row_id, field))
