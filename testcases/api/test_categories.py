import uuid

import allure
import pytest

from common.base_api import BaseApi


def unique_name():
    return "自动化分类" + uuid.uuid4().hex[:6]


@allure.feature("接口-分类")
class TestCategories:

    @allure.story("分类树包含 3 个一级分类")
    @pytest.mark.smoke
    def test_tree(self, category_api):
        tree = BaseApi.data(category_api.tree())
        assert len(tree) == 3
        assert {node["name"] for node in tree} == {"数码电子", "家居生活", "服饰箱包"}
        assert all(node["children"] == [] for node in tree)

    @allure.story("新增、编辑、删除")
    def test_crud(self, category_api):
        created = BaseApi.data(category_api.create({"name": unique_name(), "sort": 9}), 201)
        try:
            updated = BaseApi.data(category_api.update(created["id"], {"name": unique_name()}))
            assert updated["id"] == created["id"]
        finally:
            assert category_api.remove(created["id"]).status_code == 200

    @allure.story("父级设为自身返回 422")
    def test_parent_cycle(self, category_api):
        resp = category_api.update(1, {"parent_id": 1})
        BaseApi.error(resp, 422, "上级分类不合法")

    @allure.story("删除有商品的分类返回 409")
    def test_delete_with_products(self, category_api):
        resp = category_api.remove(1)
        BaseApi.error(resp, 409, "分类下存在商品，无法删除")

    @allure.story("VIEWER 不能写分类")
    def test_viewer_forbidden(self, viewer_client):
        resp = viewer_client.post("/categories", json={"name": unique_name(), "sort": 1})
        BaseApi.error(resp, 403, "无权限执行此操作")
