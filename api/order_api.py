from common.base_api import BaseApi


class OrderApi(BaseApi):
    def list(self, **params):
        return self.get("/orders", params=params)

    def detail(self, order_id):
        return super().get(f"/orders/{order_id}")

    def create(self, payload):
        return self.post("/orders", json=payload, idempotent=True)

    def update_status(self, order_id, status):
        return self.patch(f"/orders/{order_id}/status", json={"status": status})

    def refund(self, order_id, reason=None):
        payload = {"reason": reason} if reason else {}
        return self.post(f"/orders/{order_id}/refund", json=payload)
