# 被测系统

`demo_site/` 是配套的电商运营后台，用来给测试框架提供稳定的接口和页面。它不是这个仓库的主角，业务代码只保留能支撑测试的部分。

## 技术栈

- 后端：FastAPI + SQLAlchemy + SQLite
- 前端：React 18 + Ant Design 5 + Vite

## 启动

```bash
# 后端
cd demo_site/backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
ENVIRONMENT=test ENABLE_TEST_API=true TEST_TOKEN=e2e-token \
  uvicorn app.main:app --port 8001

# 前端
cd demo_site/frontend
npm install
VITE_PROXY_TARGET=http://127.0.0.1:8001 npm run dev -- --port 5174
```

访问 `http://127.0.0.1:5174`。

## 固定账号

| 角色 | 邮箱 | 密码 |
|---|---|---|
| 管理员 | admin@test.com | Admin@123 |
| 运营 | operator@test.com | Operator@123 |
| 只读 | viewer@test.com | Viewer@123 |
| 禁用 | disabled@test.com | Disabled@123 |

## 测试数据

`ENVIRONMENT=test` 时会挂载 `/_test/reset`，把数据恢复为 4 个用户、3 个分类、10 个商品、5 个订单、2 张优惠券。测试框架在每个会话开始和 UI 用例之前调用它。

也可以手动重置：

```bash
python demo_site/scripts/reset_and_seed.py
```

## 接口文档

启动后端后访问 `http://127.0.0.1:8001/docs`。
