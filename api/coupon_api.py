from common.base_api import BaseApi


class CouponApi(BaseApi):
    def list(self, **params):
        return self.get("/coupons", params=params)

    def detail(self, coupon_id):
        return super().get(f"/coupons/{coupon_id}")

    def create(self, payload):
        return self.post("/coupons", json=payload, idempotent=True)

    def update(self, coupon_id, payload):
        return self.patch(f"/coupons/{coupon_id}", json=payload)

    def update_status(self, coupon_id, enabled):
        return self.patch(f"/coupons/{coupon_id}/status", json={"enabled": enabled})

    def remove(self, coupon_id):
        return super().delete(f"/coupons/{coupon_id}")
