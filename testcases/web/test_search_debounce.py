import time

import allure

from pages.product_page import ProductPage

COUNT_SCRIPT = """
window.__productRequests = [];
if (!window.__origXhrOpen) {
  window.__origXhrOpen = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function (method, url) {
    if (String(method).toUpperCase() === 'GET' &&
        String(url).indexOf('/api/v1/products') !== -1) {
      window.__productRequests.push(String(url));
    }
    return window.__origXhrOpen.apply(this, arguments);
  };
}
"""


@allure.feature("Web UI-商品搜索")
class TestSearchDebounce:

    @allure.story("快速输入只触发一次商品查询")
    def test_keystrokes_are_debounced(self, admin_driver, web_base_url):
        page = ProductPage(admin_driver).open(web_base_url)

        admin_driver.execute_script(COUNT_SCRIPT)
        search = page.wait_visible(page.by_testid("product_search_input"))
        search.click()
        for char in "abcde":
            search.send_keys(char)
            time.sleep(0.06)

        time.sleep(1.0)
        count = admin_driver.execute_script("return window.__productRequests.length")
        assert count <= 1, (
            f"快速输入 5 个字符触发了 {count} 次 /products 请求，搜索缺少防抖"
        )
