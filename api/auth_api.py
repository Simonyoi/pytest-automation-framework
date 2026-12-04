from common.base_api import BaseApi


class AuthApi(BaseApi):
    def register(self, email, password, nickname):
        return self.post(
            "/auth/register",
            json={"email": email, "password": password, "nickname": nickname},
        )

    def login(self, email, password, code=None):
        payload = {"email": email, "password": password}
        if code is not None:
            payload["code"] = code
        return self.post("/auth/login", json=payload)

    def refresh(self, refresh_token):
        return self.post("/auth/refresh", json={"refresh_token": refresh_token})

    def logout(self, refresh_token=None):
        payload = {"refresh_token": refresh_token} if refresh_token else {}
        return self.post("/auth/logout", json=payload)

    def me(self):
        return self.get("/auth/me")

