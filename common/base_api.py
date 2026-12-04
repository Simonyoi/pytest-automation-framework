"""HTTP 客户端：鉴权、重试、幂等键和响应断言。"""
import time
import uuid

import requests

from common import coverage
from common.logger import get_logger

# 只重试服务端瞬时错误；4xx 是确定性结果，重试没有意义
RETRY_STATUS_CODES = (500, 502, 503, 504)


class BaseApi:
    def __init__(self, base_url, timeout=10, retries=0, backoff=1, token=None, extra_headers=None):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = max(0, retries)
        self.backoff = max(0, backoff)
        self.session = requests.Session()
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"
        if extra_headers:
            self.session.headers.update(extra_headers)
        self.logger = get_logger("api")

    def request(self, method, path, idempotent=False, **kwargs):
        coverage.record(method, path)
        url = self.base_url + path
        kwargs.setdefault("timeout", self.timeout)
        if idempotent:
            headers = dict(kwargs.pop("headers", {}) or {})
            headers.setdefault("Idempotency-Key", uuid.uuid4().hex)
            kwargs["headers"] = headers

        for attempt in range(self.retries + 1):
            try:
                self.logger.info(
                    "请求 %s %s | params=%s | json=%s",
                    method.upper(), url, kwargs.get("params"), kwargs.get("json"),
                )
                resp = self.session.request(method, url, **kwargs)
            except requests.exceptions.RequestException as e:
                if attempt >= self.retries:
                    self.logger.error("请求最终失败 %s %s | %s: %s",
                                      method.upper(), url, e.__class__.__name__, e)
                    raise
                self.logger.warning("请求异常(%s)，第 %s 次重试", e.__class__.__name__, attempt + 1)
                self._sleep(attempt)
                continue

            self.logger.info("响应 [%s] %s", resp.status_code, resp.text[:800])
            if resp.status_code == 429:
                self.logger.error("接口限流(429)：请降低请求频率或联系后端确认限制")
            if resp.status_code in RETRY_STATUS_CODES and attempt < self.retries:
                self.logger.warning("响应状态 %s 触发重试，第 %s 次", resp.status_code, attempt + 1)
                self._sleep(attempt)
                continue
            return resp

        raise RuntimeError(f"请求未返回响应: {method.upper()} {url}")  # pragma: no cover

    def _sleep(self, attempt):
        if self.backoff:
            time.sleep(self.backoff * (attempt + 1))

    def close(self):
        self.session.close()

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)

    def put(self, path, **kwargs):
        return self.request("PUT", path, **kwargs)

    def patch(self, path, **kwargs):
        return self.request("PATCH", path, **kwargs)

    def delete(self, path, **kwargs):
        return self.request("DELETE", path, **kwargs)

    @staticmethod
    def envelope(resp, expected_status=200):
        assert resp.status_code == expected_status, (
            f"状态码不符: 期望 {expected_status}，实际 {resp.status_code}；响应={resp.text[:500]}"
        )
        body = resp.json()
        assert body.get("code") == 0, (
            f"业务码非 0: code={body.get('code')} message={body.get('message')} "
            f"data={body.get('data')}"
        )
        return body.get("message"), body.get("data")

    @staticmethod
    def data(resp, expected_status=200):
        return BaseApi.envelope(resp, expected_status)[1]

    @staticmethod
    def error(resp, expected_status, expected_msg=None):
        assert resp.status_code == expected_status, (
            f"状态码不符: 期望 {expected_status}，实际 {resp.status_code}；响应={resp.text[:500]}"
        )
        body = resp.json()
        assert body.get("code") == expected_status, (
            f"code 与 HTTP 不一致: code={body.get('code')} status={expected_status}"
        )
        assert body.get("message"), f"错误响应缺少 message: {body}"
        if expected_msg:
            assert expected_msg in body["message"], (
                f"错误文案不符: 期望包含 {expected_msg!r}，实际 {body['message']!r}"
            )
        if expected_status == 422:
            assert isinstance(body.get("data"), dict) and body["data"].get("errors"), (
                f"422 缺少 data.errors: {body}"
            )
        return body
