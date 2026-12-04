from common.base_api import BaseApi


class UserApi(BaseApi):
    def list(self, **params):
        return self.get("/users", params=params)

    def detail(self, user_id):
        return super().get(f"/users/{user_id}")

    def create(self, payload):
        return self.post("/users", json=payload, idempotent=True)

    def update(self, user_id, payload):
        return self.patch(f"/users/{user_id}", json=payload)

    def update_status(self, user_id, status):
        return self.patch(f"/users/{user_id}/status", json={"status": status})

    def reset_password(self, user_id, new_password):
        return self.post(
            f"/users/{user_id}/reset-password", json={"new_password": new_password}
        )

    def batch_disable(self, ids):
        return self.post("/users/batch-disable", json={"ids": ids}, idempotent=True)
