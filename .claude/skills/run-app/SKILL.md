---
name: run-app
description: 启动本项目（后端 FastAPI + 前端 Vite dev），用户想运行/打开电商知识库问答系统时使用
---

# 启动电商知识库问答系统

用户输入 /run-app 时执行：

## 步骤

1. 检查后端是否已在运行：

   ```
   curl -s -m 3 http://127.0.0.1:8000/api/health && echo 在运行 || echo 没在运行
   ```

2. 检查前端是否已在运行：

   ```
   curl -s -m 3 -o /dev/null -w "%{http_code}" http://localhost:5173/ | grep -q 200 && echo 在运行 || echo 没在运行
   ```

   两个都在运行 → 告诉用户「系统已经开着了 ✅，浏览器打开 http://localhost:5173 即可」。

3. 缺哪个启动哪个（用 nohup 后台启动，防终端关闭进程被带走）：

   后端（没在运行时）：
   ```
   cd /Users/guojingyi/LongChainRAG/backend && nohup .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 > /tmp/lcr-uvicorn.log 2>&1 &
   sleep 4
   curl -s -m 3 http://127.0.0.1:8000/api/health && echo 后端启动成功 || echo 后端启动失败
   ```

   前端（没在运行时）：
   ```
   cd /Users/guojingyi/LongChainRAG/frontend && nohup npm run dev > /tmp/lcr-vite.log 2>&1 &
   sleep 6
   curl -s -m 3 -o /dev/null -w "%{http_code}" http://localhost:5173/ | grep -q 200 && echo 前端启动成功 || echo 前端启动失败
   ```

   启动失败 → 查看 `/tmp/lcr-uvicorn.log` 或 `/tmp/lcr-vite.log` 的报错，尝试修复，或把原因告诉用户。

4. 都就绪后告诉用户：
   - 浏览器打开 **http://localhost:5173**
   - 管理员：admin / 123456（可进「知识库管理」上传 PDF）；普通用户自行注册

## 备注

- 健康接口 `/api/health` 会返回 `api_key_configured`：为 false 说明 backend/.env 没配百炼 Key，问答会失败，提醒用户
- 业务数据在 `backend/data/`（app.db、chroma/、uploads/），删除即重置数据
- 停止服务：`pkill -f "uvicorn app.main:app"`（后端）、`pkill -f vite`（前端）
- 开发调试需要热重载时，后端改用 `--reload` 参数前台启动
