"""商品管理：列表 / 筛选 / 新增 / 删除"""
from selenium.webdriver.common.by import By

from common.base_page import BasePage


class ProductPage(BasePage):
    def open(self, base_url, query=""):
        self.driver.get(f"{base_url}/products{query}")
        self.wait_page_ready("product-list")
        return self

    def total(self):
        return int(self.find(self.by_page("product-list")).get_attribute("data-total"))

    def filter_status(self, value):
        self.select_option("product_status_filter", value)
        self.wait_page_ready("product-list")

    def add(self):
        self.click_testid("product_add_btn")
        self.wait_modal("product_modal", "open")
        return self

    def fill(self, name, sku, price, stock, category_id=1):
        self.input_testid("product_name_input", name)
        self.input_testid("product_sku_input", sku)
        self.click_testid("product_category_select")
        self.click_testid(f"cascader_option_{category_id}")
        self.input_testid("product_price_input", price)
        self.input_testid("product_stock_input", stock)
        return self

    def submit(self):
        self.click_testid("product_submit_btn")
        return self

    def wait_modal(self, modal_testid, state):
        self.wait_present(
            (By.CSS_SELECTOR, f'[data-testid="{modal_testid}"][data-state="{state}"]')
        )

    def delete(self, product_id):
        self.confirm(f"product_delete_btn_{product_id}")
        self.wait_toast("success", "商品删除成功")

    def row_cell(self, product_id, field):
        return self.cell_text("product_table", product_id, field)
