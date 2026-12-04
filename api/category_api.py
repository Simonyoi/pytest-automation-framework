from common.base_api import BaseApi


class CategoryApi(BaseApi):
    def tree(self):
        return self.get("/categories")

    def create(self, payload):
        return self.post("/categories", json=payload, idempotent=True)

    def update(self, category_id, payload):
        return self.patch(f"/categories/{category_id}", json=payload)

    def remove(self, category_id):
        return super().delete(f"/categories/{category_id}")
