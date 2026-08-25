---
name: rebuild-app
description: 项目全量重建验证：前后端测试全绿 + 前端重新构建；改完代码后确认系统完好时使用
---

# 全量重建验证

用户输入 /rebuild-app 时执行：

（本项目是 Web 应用无需打包安装包，重建 = 测试回归 + 前端产物重新构建。）

## 步骤

1. 后端测试回归，全绿再继续：

   ```
   cd /Users/guojingyi/LongChainRAG/backend && .venv/bin/python -m pytest
   ```

   有失败 → 把失败测试的「名称、预期、实际」告诉用户，先修再继续（可交给 tester 子代理）。

2. 前端类型检查 + 测试 + 构建：

   ```
   cd /Users/guojingyi/LongChainRAG/frontend && npx tsc --noEmit && npm test && npm run build
   ```

   任一步失败 → 把报错告诉用户，一起排查。

3. 重启服务让改动生效（后端无 --reload 时改了 Python 代码必须重启）：

   ```
   pkill -f "uvicorn app.main:app" 2>/dev/null; sleep 1
   cd /Users/guojingyi/LongChainRAG/backend && nohup .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 > /tmp/lcr-uvicorn.log 2>&1 &
   sleep 4
   curl -s -m 3 http://127.0.0.1:8000/api/health && echo 重建完成 || echo 重启失败
   ```

   成功 → 告诉用户「重建完成 ✅ 测试全绿，前端已重新构建，后端已重启」，提醒浏览器刷新页面（前端 Vite 会自动热更新，如页面异常按 Cmd+Shift+R 强制刷新）。

## 备注

- 重建**不会**影响业务数据（backend/data/ 不参与构建）
- 依赖环境坏了时的完整重建：后端删 `.venv` 后重装（`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`，pip 已配阿里云镜像）；前端删 `node_modules` 后 `npm install`（npm 缓存已在 ~/.npmrc 全局修复）
- 前端依赖若有大版本升级，注意 antd 6 / react-router 7 的 API 兼容性
