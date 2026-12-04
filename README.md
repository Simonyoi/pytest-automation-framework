# Pytest 自动化测试框架（接口 + Web UI）

[![CI](https://github.com/Simonyoi/pytest-automation-framework/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Simonyoi/pytest-automation-framework/actions/workflows/ci.yml)
[![Allure Report](https://img.shields.io/badge/Allure-report-blue)](https://simonyoi.github.io/pytest-automation-framework/)
[![API coverage](https://img.shields.io/badge/API%20coverage-35%2F35-brightgreen)](#测试结果)

基于 Pytest 的接口与 UI 自动化项目：接口用 Requests 封装服务层，页面用 Selenium 的 Page Object 管理，数据放在 YAML 里，报告用 Allure。

被测系统在 `demo_site/`，是一个配套的电商后台，用来提供稳定的接口和页面。框架本身不依赖具体业务，换一套 `api/` 和 `pages/` 就能测别的系统。

## 技术栈

| 方向 | 实现 |
|---|---|
| 测试框架 | Pytest（fixture、parametrize、markers） |
| 接口 | Requests + 自定义 `BaseApi` |
| UI | Selenium WebDriver + Page Object |
| 数据 | YAML（`data/`） |
| 报告 | Allure + pytest-html |
| 日志 | logging，按天写入 `logs/` |
| 失败现场 | 自动截图并附到 Allure |

## 目录

```
.
├── api/                  # 接口服务层，一个业务域一个类
├── common/               # BaseApi / BasePage / 日志 / YAML 读取
├── config/               # 地址、账号、超时
├── data/                 # 接口和 UI 的测试数据
├── pages/                # 页面对象
├── testcases/
│   ├── api/              # 93 条接口用例
│   └── web/              # 22 条 UI 用例
├── tools/run.py          # 起停 demo_site 并执行 pytest
├── conftest.py           # 服务探测、数据重置、角色令牌
├── pytest.ini
├── requirements.txt
└── demo_site/            # 被测系统（FastAPI + React + SQLite）
```

## 快速开始

需要 Python 3.11、Node 18+、Chrome 或 Edge。

```bash
# 框架环境：pytest 9.2.0
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 被测系统单独一个环境：它锁定 pytest 8.3.4，不能和框架装在一起
python -m venv demo_site/backend/.venv
demo_site/backend/.venv/bin/pip install -r demo_site/backend/requirements.txt
# Windows: demo_site\backend\.venv\Scripts\pip install -r demo_site\backend\requirements.txt

npm install --prefix demo_site/frontend
```

启动 demo 服务并跑全部用例：

```bash
python tools/run.py
```

脚本会启动后端的 8001 端口和前端的 5174 端口，跑完自动关闭。常用参数：

```bash
python tools/run.py --headed            # 打开浏览器窗口
python tools/run.py --browser chrome    # 换 Chrome（默认 Edge）
python tools/run.py testcases/api -q    # 只跑接口
python tools/run.py -m smoke -q         # 冒烟集
python tools/run.py --no-stack          # 服务已启动，只跑用例
```

服务也可以手动启动：

```bash
# 终端 1
cd demo_site/backend
ENVIRONMENT=test ENABLE_TEST_API=true TEST_TOKEN=e2e-token \
  uvicorn app.main:app --port 8001

# 终端 2
cd demo_site/frontend
VITE_PROXY_TARGET=http://127.0.0.1:8001 npm run dev -- --port 5174
```

## 被测系统

`demo_site/` 是一个小型电商运营后台，包含登录、看板、商品、分类、订单、优惠券和用户管理。它只为测试提供数据，业务代码不是这个仓库的重点。

固定账号（`demo_site/backend/app/seed.py`）：

| 角色 | 邮箱 | 密码 |
|---|---|---|
| 管理员 | admin@test.com | Admin@123 |
| 运营 | operator@test.com | Operator@123 |
| 只读 | viewer@test.com | Viewer@123 |
| 禁用账号 | disabled@test.com | Disabled@123 |

用例开始前会调用 `/_test/reset` 把数据恢复成 4 个用户、3 个分类、10 个商品、5 个订单、2 张优惠券。这个接口只在 `ENVIRONMENT=test` 时挂载。

## 框架设计

### 三层分离

- `api/`：只负责拼路径和参数，返回 `Response`，不做断言。
- `pages/`：只负责页面元素和操作，不写业务判断。
- `testcases/`：写场景和断言，读 `data/` 里的数据。

改接口路径只动 `api/`，改页面定位只动 `pages/`，改测试数据只动 `data/`。

### fixture

- `session`：配置、服务探测、数据重置、三个角色的 token。
- `function`：接口客户端、driver，用完即关，用例之间不共享状态。
- 数据重置放在会话开始；UI 用例开始前再重置一次，避免接口用例改过的订单影响页面断言。

### 登录态

UI 用例不逐条点登录表单。先用接口拿 token，再写入 localStorage 的 `ecommerce-admin-auth`，直接进看板。只有登录相关的用例才走真实表单。

### 定位与等待

页面统一使用 `data-testid`、`data-page`、`data-loading`、`data-row-key` 这些稳定锚点，不用 `nth-child` 和动态 class。列表就绪的判断是 `[data-page=...][data-loading="false"]`。

AntD 的下拉和日期在 Portal 里，先点开再点选项；弹窗关闭后 DOM 还在，用 `data-state` 判断开合；表格用 `tr[data-row-key]` 和 `td[data-col]` 定位。

## 用例

| 方向 | 数量 | 覆盖 |
|---|---|---|
| 接口 | 93 | 认证、用户、商品、分类、订单、优惠券、看板、权限矩阵、契约、幂等、金额/库存/禁用令牌等回归 |
| Web UI | 22 | 登录、看板、商品、订单、优惠券、分类、用户、权限、搜索防抖 |
| 冒烟 | 13 | 两个方向的登录、列表、创建、下单、退款等主链路 |

## 测试结果

本地（Windows 11 / Python 3.11 / Edge 无头）最近一次全量：

```text
115 passed in 114s
接口覆盖率: 35/35 (100%)
后端代码覆盖率: 89%
```

报告在 `reports/html/report.html`，Allure 结果在 `reports/allure_results`：

```bash
allure serve reports/allure_results
```

## 持续集成

`push` / `pull_request` 会跑两类任务：

- `test`：ubuntu-latest + Chrome 无头，启动 `demo_site` 后跑全部 115 条，上传 Allure、JUnit、截图和接口覆盖率。
- `coverage`：在 `demo_site/backend` 跑 `pytest-cov`，上传 `coverage.xml` 和 HTML。

主分支推送后，`report` 任务会把 Allure 结果发布到 GitHub Pages。首次使用需要在仓库 Settings → Pages 里把 Source 设为 `gh-pages` 分支。

## 已知限制

- SQLite 单文件，UI 用例串行执行，没有接 xdist。
- AntD `Spin` 包裹的抽屉根节点在 Selenium 下 `text` 可能为空，订单详情改为断言内部明细表。
- AntD 复选框的原生 input 被 label 遮住，用 JS 点击。
- 测试会重置数据库，不要指向有真实数据的库。



