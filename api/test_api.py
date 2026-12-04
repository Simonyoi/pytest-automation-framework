from common.base_api import BaseApi


class TestApi(BaseApi):
    def __init__(self, base_url, test_token="e2e-token", **kwargs):
        super().__init__(base_url, extra_headers={"X-Test-Token": test_token}, **kwargs)

    def reset(self):
        return self.post("/_test/reset")

    def state(self):
        return self.get("/_test/state")
