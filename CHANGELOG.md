# 更新说明

本文件记录项目的版本变更，便于在 GitHub 上直接查看迭代过程。

## v0.5.0 - 2026-12-16

对应提交：Agent 编排工作流

### 新增
- `POST /api/agent/run`：Plan → Tools → Generate → Critic → Revise 多阶段 Agent 工作流
- Agent 自动调用 Tavily / RAG 工具，并基于 `eval.py` 评分自动修订低分文案
- 返回可观测的步骤 trace、评分与修订次数
- LLM 调用重试升级为 3 次 + 指数退避（1s / 2s）

### 变更
- 测试新增 Agent 正常流程、低分自动修订、规划器降级、空目标校验等用例（共 33 个）
- `README.md`：新增 Agent 工作流章节，更新架构图与技术栈

## v0.4.0 - 2026-12-16

对应提交：后端异步化与 RAG 持久化升级

### 新增
- 全链路异步：LLM / Tavily 搜索 / embedding 均改用 `httpx.AsyncClient`
- RAG 知识库持久化到 SQLite，支持多文档管理，服务重启不丢失
- 环境变量配置（`.env` / `.env.example`）与请求日志中间件
- pytest-cov 行覆盖率统计

### 变更
- `requirements.txt`：用 `httpx` + `python-dotenv` 替换 `requests`
- `README.md`：更新架构图、技术栈、配置说明与接口文档
- `tests/test_app.py`：适配异步接口，新增多文档、搜索查询等用例（29 个）

## v0.3.0 - 2026-12-15

对应提交：文档与仓库专业化

### 新增
- `assets/demo.png`：应用首页截图，用于 README 展示
- `CONTRIBUTING.md`：贡献指南
- `.editorconfig`：统一的编辑器代码风格规范
- `.gitignore`：补充 `.pytest_cache/`、`.coverage`、`htmlcov/` 等忽略规则

### 变更
- `README.md`：新增徽章、界面预览、Docker 部署说明，重构目录结构与 License 信息

## v0.2.1 - 2026-12-05

对应提交：CI 修复

### 修复
- `pytest.ini`：增加 `pythonpath = .`，解决 CI 中 `ModuleNotFoundError: No module named 'app'`
- `.github/workflows/test.yml`：改用 `python -m pytest -v` 运行测试，保持与本地一致

## v0.2.0 - 2026-12-05

对应提交：`428b899`（测试与工程规范）

### 新增
- `tests/test_app.py`：22 个 pytest 用例，覆盖工具函数、请求校验与全部主要 API
- `requirements-dev.txt`：分离开发与测试依赖
- `pytest.ini`：统一 pytest 运行配置
- `.github/workflows/test.yml`：push 到 `main` 或提交 PR 时自动运行测试
- `CHANGELOG.md`：本更新说明

### 变更
- `README.md`：补全实际接口列表（SSE、refine、RAG、history）
- `README.md`：新增「测试与工程规范」章节

### 修复
- `app.py`：模块注释中的模型名称由「DeepSeek」修正为「兼容 OpenAI 格式的大模型（默认智谱 GLM）」

## v0.1.0 - 2026-12-05

对应提交：`b987b77`（初始可用版本）

### 新增
- FastAPI 后端 + 原生前端，同源部署
- 4 类意图路由与平台差异化 Prompt，结构化 JSON 输出
- SSE 流式生成、多轮 refine
- Tavily 联网搜索增强，失败时自动降级
- 内存向量 RAG：文本切块、智谱 embedding、余弦相似度
- SQLite 生成历史
- Dockerfile / docker-compose 与 PyInstaller 打包配置
- 规则化评测脚本 `eval.py`
