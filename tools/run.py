"""启动 demo_site 并运行 pytest。

用法：
    python tools/run.py                # 起服务 -> 跑全部用例 -> 关服务
    python tools/run.py --headed       # 有头浏览器
    python tools/run.py --no-stack     # 服务已启动，只跑用例
    python tools/run.py testcases/api  # 透传 pytest 参数
"""
import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo_site"
REPORTS = ROOT / "reports" / "stack"


def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def wait_http(url: str, seconds: int = 45) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status < 500:
                    return
        except Exception:
            time.sleep(0.5)
    raise SystemExit(f"服务启动超时: {url}，日志见 {REPORTS}")


def backend_python() -> str:
    custom = os.getenv("DEMO_BACKEND_PYTHON")
    if custom:
        return custom
    for candidate in (
        DEMO / "backend/.venv/Scripts/python.exe",
        DEMO / "backend/.venv/bin/python",
    ):
        if candidate.exists():
            return str(candidate)
    return sys.executable


def stop(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-stack", action="store_true", help="跳过服务启动")
    parser.add_argument("--headed", action="store_true", help="显示浏览器窗口")
    parser.add_argument("--browser", default="edge", choices=["chrome", "edge"])
    parser.add_argument("--backend-port", type=int, default=8001)
    parser.add_argument("--frontend-port", type=int, default=5174)
    parser.add_argument("pytest_args", nargs=argparse.REMAINDER)
    args, unknown = parser.parse_known_args()

    pytest_args = unknown + args.pytest_args
    if pytest_args and pytest_args[0] == "--":
        pytest_args = pytest_args[1:]

    REPORTS.mkdir(parents=True, exist_ok=True)
    started = []

    try:
        if not args.no_stack:
            if not port_open(args.backend_port):
                env = os.environ.copy()
                env.update(
                    ENVIRONMENT="test",
                    ENABLE_TEST_API="true",
                    TEST_TOKEN="e2e-token",
                    DATABASE_URL="sqlite:///./demo.sqlite3",
                    UPLOAD_DIR="./uploads",
                )
                backend_log = (REPORTS / "backend.log").open("w", encoding="utf-8")
                proc = subprocess.Popen(
                    [backend_python(), "-m", "uvicorn", "app.main:app",
                     "--host", "127.0.0.1", "--port", str(args.backend_port)],
                    cwd=DEMO / "backend",
                    env=env,
                    stdout=backend_log,
                    stderr=subprocess.STDOUT,
                )
                started.append(proc)
                wait_http(f"http://127.0.0.1:{args.backend_port}/api/v1/health")

            if not port_open(args.frontend_port):
                npm = shutil.which("npm.cmd") or shutil.which("npm") or "npm"
                env = os.environ.copy()
                env["VITE_PROXY_TARGET"] = f"http://127.0.0.1:{args.backend_port}"
                frontend_log = (REPORTS / "frontend.log").open("w", encoding="utf-8")
                proc = subprocess.Popen(
                    [npm, "run", "dev", "--", "--port", str(args.frontend_port)],
                    cwd=DEMO / "frontend",
                    env=env,
                    stdout=frontend_log,
                    stderr=subprocess.STDOUT,
                )
                started.append(proc)
                wait_http(f"http://127.0.0.1:{args.frontend_port}")

        env = os.environ.copy()
        env["AUTOTEST_API_BASE_URL"] = f"http://127.0.0.1:{args.backend_port}/api/v1"
        env["AUTOTEST_WEB_BASE_URL"] = f"http://127.0.0.1:{args.frontend_port}"
        env["WEB_BROWSER"] = args.browser
        env["WEB_HEADLESS"] = "0" if args.headed else "1"

        print(f"接口: {env['AUTOTEST_API_BASE_URL']}")
        print(f"页面: {env['AUTOTEST_WEB_BASE_URL']}")
        print(f"浏览器: {args.browser}（{'有头' if args.headed else '无头'}）")

        return subprocess.call([sys.executable, "-m", "pytest", *pytest_args], env=env)
    finally:
        for proc in reversed(started):
            stop(proc)


if __name__ == "__main__":
    raise SystemExit(main())
