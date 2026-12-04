import uuid

import allure

from common.base_api import BaseApi


@allure.feature("接口-幂等")
class TestIdempotency:

    @allure.story("同一 Idempotency-Key 重复提交返回 409")
    def test_duplicate_submit(self, admin_client):
        key = uuid.uuid4().hex
        payload = {
            "code": "IDEM" + uuid.uuid4().hex[:6].upper(),
            "type": "FULL_REDUCTION",
            "threshold": 10000,
            "value": 1000,
            "expire_at": "2030-12-31T00:00:00+08:00",
        }
        first = admin_client.post("/coupons", json=payload, headers={"Idempotency-Key": key})
        BaseApi.envelope(first, 201)
        try:
            replay = admin_client.post("/coupons", json=payload, headers={"Idempotency-Key": key})
            BaseApi.error(replay, 409, "请勿重复提交")
        finally:
            admin_client.delete(f"/coupons/{BaseApi.data(first, 201)['id']}")
