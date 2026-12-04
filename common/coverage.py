"""接口覆盖率：记录实际请求路径，与 OpenAPI 比对。"""
import json
import os
from pathlib import Path
from urllib.parse import urlparse

import requests

RECORDS = []


def record(method: str, path: str) -> None:
    RECORDS.append((method.upper(), path.split("?")[0]))


def reset() -> None:
    RECORDS.clear()


def _match(path: str, templates: list[str]) -> str:
    parts = [p for p in path.split("/") if p]
    for template in templates:
        tpl_parts = [p for p in template.split("/") if p]
        if len(parts) != len(tpl_parts):
            continue
        if all(t.startswith("{") or t == p for t, p in zip(tpl_parts, parts)):
            return template
    return path


def write_report(api_base_url: str, out_dir: str = "reports") -> dict | None:
    parsed = urlparse(api_base_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    spec = None
    for url in (f"{api_base_url}/openapi.json", f"{origin}/openapi.json"):
        try:
            response = requests.get(url, timeout=5)
            if response.status_code != 200:
                continue
            body = response.json()
            if isinstance(body, dict) and body.get("paths"):
                spec = body
                break
        except Exception:
            continue
    if spec is None:
        return None

    base_path = parsed.path.rstrip("/")
    operations = []
    for path, item in spec.get("paths", {}).items():
        relative = path
        if base_path and path.startswith(base_path):
            relative = path[len(base_path):] or "/"
        if "/_test/" in relative or relative == "/health":
            continue
        for method in item:
            if method.lower() in {"get", "post", "put", "patch", "delete"}:
                operations.append((method.upper(), relative))

    templates = sorted({relative for _, relative in operations})
    covered = {(method, _match(path, templates)) for method, path in RECORDS}
    rows = []
    for method, relative in sorted(operations):
        rows.append((method, relative, (method, relative) in covered))

    hit = sum(1 for _, _, ok in rows if ok)
    total = len(rows)
    percent = round(hit / total * 100, 1) if total else 0.0

    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    payload = {
        "covered": hit,
        "total": total,
        "percent": percent,
        "endpoints": [
            {"method": method, "path": path, "covered": ok}
            for method, path, ok in rows
        ],
    }
    (output / "api-coverage.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        "# 接口覆盖率",
        "",
        f"覆盖 **{hit}/{total}**（{percent}%），不含 `/health` 与 `/_test/*`。",
        "",
        "| 方法 | 路径 | 覆盖 |",
        "|---|---|---|",
    ]
    lines += [f"| {method} | `{path}` | {'是' if ok else '否'} |" for method, path, ok in rows]
    markdown = "\n".join(lines) + "\n"
    (output / "api-coverage.md").write_text(markdown, encoding="utf-8")

    print(f"接口覆盖率: {hit}/{total} ({percent}%)")
    summary_file = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as handle:
            handle.write(markdown + "\n")
    return payload



