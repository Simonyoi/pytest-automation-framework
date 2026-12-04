from common.base_api import BaseApi


class ProductApi(BaseApi):
    def list(self, **params):
        return self.get("/products", params=params)

    def detail(self, product_id):
        return super().get(f"/products/{product_id}")

    def create(self, payload):
        return self.post("/products", json=payload, idempotent=True)

    def update(self, product_id, payload):
        return self.patch(f"/products/{product_id}", json=payload)

    def update_status(self, product_id, status):
        return self.patch(f"/products/{product_id}/status", json={"status": status})

    def remove(self, product_id):
        return super().delete(f"/products/{product_id}")
