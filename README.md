# 电商商品知识库问答系统（LongChainRAG）

基于 **LangChain** 框架的企业级 RAG 知识库问答系统：管理员上传商品文档（PDF）构建知识库，
用户通过浏览器提问，系统检索知识库生成回答，并在回答中标注 `[1][2]` 引用来源（文件名/页码/原文片段）。

## 功能一览

| 功能 | 说明 |
|---|---|
| 知识库管理 | 仅管理员（admin）可访问：PDF 上传/删除/重新索引/全库重建、处理进度、重复文档秒拒 |
| 知识库问答 | 回答严格依据知识库，逐字流式输出，`[n]` 上标点击查看引用片段，消息下方附引用卡片；知识库无相关内容时明确告知、不编造 |
| 多用户多会话 | 每用户独立会话列表，会话可重命名/删除，历史对话持久化，随时登录找回 |
| 账户体系 | 注册（成功即登录）/登录/修改密码；admin/123456 管理员，普通用户访问管理接口一律 403 |
| 增强功能 | 回答点赞/点踩、相似问题推荐（猜你想问）、停止生成、知识库统计面板（含缓存命中率） |

## 技术栈

| 层 | 选型 |
|---|---|
| RAG 框架 | LangChain 1.x（LCEL、text-splitters、langchain-chroma） |
| 模型服务 | 阿里云百炼 DashScope：qwen-plus（LLM）+ text-embedding-v3 1024维（Embedding）+ gte-rerank-v2（重排） |
| 向量库 | ChromaDB（嵌入式持久化，HNSW cosine 索引） |
| 关系存储 | SQLite + SQLAlchemy 2 async（WAL 模式） |
| 后端 | Python FastAPI（全异步，SSE 流式） |
| 前端 | React 19 + Ant Design 6 + Vite + zustand |
| 部署 | 纯本机运行，零外部服务、无需 Docker |

## 快速开始

前置：Python 3.14+、Node 20+。

### 1. 配置百炼 API Key

1. 打开 [阿里云百炼控制台](https://bailian.console.aliyun.com/) → API-KEY → 创建/复制 Key；
2. 编辑 `backend/.env`，把 Key 填入 `DASHSCOPE_API_KEY=`。

> `.env` 已由 `backend/.env.example` 模板生成，其中 `JWT_SECRET` 已随机化；
> `ADMIN_INITIAL_PASSWORD` 控制首次启动播种的 admin 密码（默认 123456，登录后请尽快修改）。

### 2. 启动后端（端口 8000）

```bash
cd backend
python3 -m venv .venv          # 已创建可跳过
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### 3. 启动前端（端口 5173）

```bash
cd frontend
npm install
npm run dev
```

浏览器访问 http://localhost:5173 ，使用 **admin / 123456** 登录（管理员），
或注册普通账号体验问答。前端 dev server 已代理 `/api` 到后端。

### 4. 生成样例知识库文档（可选）

```bash
cd backend
.venv/bin/pip install reportlab    # 仅生成样例需要
.venv/bin/python scripts/make_sample_pdf.py
# → data/sample/智能蓝牙耳机X9说明书.pdf，可在管理页上传体验完整链路
```

## 测试

```bash
# 后端：pytest（43 个用例）
cd backend && .venv/bin/python -m pytest

# 前端：Vitest（12 个用例）
cd frontend && npm test
```

**后端**覆盖：认证/权限 403、SSE 流式问答全链路（monkeypatch 模型，无需 Key）、
引用提取（含注入样例）、中文分块、上传校验、会话隔离、bcrypt/JWT 纯逻辑、限流器滑动窗口、embedding 编解码。

**前端**覆盖：SSE 事件块解析（含 \r\n 与脏数据容错）、API 错误文案提取。

**测试规范**：项目级技能 `.claude/skills/unit-test`（从用户级技能迁移），只测纯逻辑、
测试文件与源码同目录、正常/异常情况都要覆盖。

手动验收清单见 [scripts/e2e_checklist.md](backend/scripts/e2e_checklist.md)。

## 架构与性能优化要点

- **全异步链路**：FastAPI async + aiosqlite；DashScope/Chroma 同步 SDK 经线程池桥接，事件循环零阻塞
- **流式问答**：检索（改写→召回→重排）在首 token 前完成；delta 100ms 批量 flush；客户端断开自动取消并保留已生成内容
- **三级检索漏斗**：多轮查询改写 → 向量召回 20 条 MMR 消重取 8 → gte-rerank 重排取 4（阈值 0.3 过滤）
- **三级 Embedding 缓存**：整文件 sha256 去重（重复上传秒拒）→ SQLite 分块级缓存（reindex/rebuild 零成本）→ 查询改写进程内 LRU
- **后台索引不阻塞 API**：上传即返回，状态机 + 进度驱动前端轮询，失败可单文档重试
- **限流**：登录 10 次/分/IP（防爆破）、问答 20 次/分/用户（控成本）、上传 30 次/分/IP
- **单 worker 部署**：嵌入式 Chroma 非多进程安全，进程内缓存（LRU/SDK 连接复用）全部生效

## 关键配置（backend/.env）

| 变量 | 说明 |
|---|---|
| `DASHSCOPE_API_KEY` | 百炼平台 API Key（必填） |
| `JWT_SECRET` | JWT 签名密钥（已随机生成，勿外泄） |
| `ADMIN_INITIAL_PASSWORD` | admin 播种密码，仅首次启动生效 |

其余模型/RAG 参数（embedding 维度、分块大小、重排阈值、限流等）见 `backend/app/config.py`。

## 已知限制与说明

- **仅支持文字版 PDF**：扫描件（图片型 PDF）无法提取文本，会上传失败并提示；
- **Python 3.14 已完整验证**（chromadb 1.5.9 abi3 wheel 可用）。若未来某依赖缺 cp314 wheel，
  降级预案：`curl https://pyenv.run | bash && pyenv install 3.12` 后重建 venv；
- **扫描件 OCR**、SQLite FTS5 全文检索双路融合（RRF）为规划中的增强项。
