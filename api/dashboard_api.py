from common.base_api import BaseApi


class DashboardApi(BaseApi):
    def summary(self):
        return self.get("/dashboard/summary")
