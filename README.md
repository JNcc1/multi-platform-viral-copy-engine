# AI 爆款文案工坊 · 多平台内容生成引擎

> 一次输入，多平台分发。基于大语言模型（LLM）的内容生成应用：选择「意图」→ 输入素材 → 自动生成适配 **小红书 / 抖音 / B站 / 小黑盒**（可自定义）的爆款文案，并附带「引流标签」与「配图提示词」。支持联网搜索、多模型切换、持久化 RAG 与单文件 exe 分发。

[![CI](https://github.com/JNcc1/multi-platform-viral-copy-engine/actions/workflows/test.yml/badge.svg)](https://github.com/JNcc1/multi-platform-viral-copy-engine/actions/workflows/test.yml)
[![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

## 🖥 界面预览

![AI 爆款文案工坊界面预览](assets/demo.png)

## ✨ 功能特性

- **意图路由（Intent Routing）**：4 个场景按需分流，动态组装不同 Prompt
  - ① AI 资讯/新闻 → 生成适配平台推文
  - ② AI 工具分享 → 清洗重写已有测评 / 自由生成
  - ③ AI 论文解读 → 正向见解 + 引导讨论
  - ④ App 运营推广 → 竞品对比 / 种草计划
- **提示词工程**：去 AI 味约束、多平台调性控制、结构化 JSON 输出、字数档位（短/中/长/自定义）
- **全链路异步**：LLM / 搜索 / embedding 均基于 `httpx.AsyncClient`，不阻塞事件循环
- **流式输出（SSE）**：`stream=True` 逐 token 生成，前端流式接收
- **多轮对话 / 上下文管理**：基于上一轮结果继续修改（refine）
- **Agent 编排**：Plan（规划）→ Tools（联网搜索 / RAG）→ Generate（生成）→ Critic（规则自评）→ Revise（低分自动修订），返回完整步骤 trace
- **RAG 知识库（持久化）**：多文档上传 → 切块 → embedding（智谱）→ SQLite 持久化 → 余弦相似度检索 → 增强生成
- **联网搜索增强**：接入 Tavily API，意图 1/3 可先检索再生成（失败自动降级）
- **多模型兼容**：OpenAI 兼容格式，支持 DeepSeek / 智谱 GLM 等
- **环境变量配置**：通过 `.env` 覆盖模型、超时、日志级别等参数
- **结构化日志**：请求日志中间件，记录方法 / 路径 / 状态码 / 耗时（不落 Key）
- **SQLite 历史记录**：生成结果持久化，可回溯
- **生成质量评测**：`eval.py` 规则化打分脚本
- **容器化部署**：Dockerfile + docker-compose
- **响应式前端**：背景轮播、樱花/星光粒子、玻璃拟态 UI（手机可用）
- **API Key 安全**：前端注入、不落盘、不硬编码
- **单文件打包**：PyInstaller 打包 exe，免安装分发

## 🏗 架构

```mermaid
flowchart LR
    subgraph 前端["前端（原生 HTML/CSS/JS）"]
        UI["意图路由 UI"]
        FORM["素材表单"]
        RESULT["结果展示 + 复制"]
        BG["背景轮播 / 粒子"]
    end

    subgraph 后端["后端（FastAPI · app.py · 全异步）"]
        API["/api/generate · /api/agent/run"]
        AGENT["Agent 编排（Plan / Tools / Critic / Revise）"]
        ROUTER["意图路由 & Prompt 组装"]
        SEARCH["Tavily 联网搜索"]
        RAG["RAG 知识库（SQLite 持久化）"]
        LLM["LLM 调用层（httpx.AsyncClient）"]
    end

    subgraph 外部["外部服务"]
        MODEL["LLM API<br/>(DeepSeek / 智谱 GLM)"]
        TAVILY["Tavily 搜索 API"]
        EMB["智谱 Embedding API"]
    end

    UI --> API
    FORM --> API
    API --> ROUTER
    API --> AGENT
    AGENT --> ROUTER
    ROUTER --> SEARCH
    ROUTER --> RAG
    ROUTER --> LLM
    SEARCH --> TAVILY
    RAG --> EMB
    LLM --> MODEL
    API --> RESULT
```

**数据流（生成）**：前端填 API Key + 选意图 + 贴素材 → `POST /api/generate` → 后端按意图组装 System Prompt（含平台调性/字数/去 AI 味）→（可选）Tavily 检索补充 + RAG 知识库增强 → 调用 LLM（OpenAI 兼容）→ 返回 JSON → 前端渲染各平台文案 + 标签 + 图文提示词。

**数据流（Agent）**：`POST /api/agent/run` 接收自然语言目标 → 规划器拆解意图与素材 → 自动调用搜索 / RAG 工具 → 生成文案 → 规则 Critic 打分 → 低于阈值时自动修订 → 返回结果、评分与完整步骤 trace。

## 🛠 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.8+ / FastAPI / Uvicorn / httpx（异步） |
| 前端 | 原生 HTML / CSS / JavaScript（Canvas 粒子） |
| LLM | OpenAI 兼容 API（DeepSeek、智谱 GLM 等） |
| 搜索 | Tavily API |
| 向量检索 | 智谱 Embedding + 纯 Python 余弦相似度 + SQLite |
| Agent 编排 | 自研 Plan → Tools → Generate → Critic → Revise 工作流（无 LangChain 依赖） |
| 测试 | pytest / pytest-cov / FastAPI TestClient |
| 配置 | python-dotenv / 环境变量 / .env |
| 打包 | PyInstaller |
| 部署 | Docker / Docker Compose |

## 🚀 快速开始

### 本地运行

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 启动服务
python app.py
# 或：uvicorn app:app --host 0.0.0.0 --port 8000

# 3. 浏览器打开
# http://127.0.0.1:8000
```

启动后在页面上填 API Key 即可使用（Key 不落盘）。

### Docker 运行

```bash
docker compose up --build
# 打开 http://127.0.0.1:8000
```

## 🔑 配置说明

### 模型切换

通过环境变量或项目根目录的 `.env` 文件配置（参考 `.env.example`），启动时会自动加载。默认使用智谱 GLM（`glm-4-flash` 免费）：

```bash
API_BASE=https://open.bigmodel.cn/api/paas/v4
MODEL=glm-4-flash

# 或 DeepSeek
# API_BASE=https://api.deepseek.com
# MODEL=deepseek-chat
```

其他可配置项：`REQUEST_TIMEOUT`（请求超时秒数）、`LOG_LEVEL`（日志级别）。

### API Key 获取

- **智谱 GLM**：bigmodel.cn → 控制台 → API Keys（`id.secret` 格式）
- **DeepSeek**：platform.deepseek.com → API Keys → 创建（`sk-` 开头）
- **Tavily**（可选，联网搜索）：tavily.com → Dashboard（`tvly-` 开头）

## 📁 目录结构

```
.
├── app.py                 # FastAPI 后端（意图路由 + 异步生成 + 持久化 RAG + 静态托管）
├── eval.py                # 生成质量规则化评测脚本
├── requirements.txt       # 运行依赖
├── requirements-dev.txt   # 开发与测试依赖
├── pytest.ini             # pytest 配置（含覆盖率）
├── Dockerfile
├── docker-compose.yml
├── CHANGELOG.md           # 版本更新说明
├── CONTRIBUTING.md        # 贡献指南
├── LICENSE                # MIT 许可
├── .editorconfig          # 编辑器风格规范
├── .env.example           # 环境变量示例
├── .github/workflows/     # GitHub Actions CI
│   └── test.yml
├── frontend/              # 前端
│   ├── index.html
│   ├── style.css
│   ├── app.js
│   └── images/            # 背景图（bg1~bg6，可替换）
├── tests/                 # 单元测试
│   └── test_app.py
├── assets/                # 项目展示素材
│   └── demo.png
└── *.spec                 # PyInstaller 打包配置
```

> `dist/` 打包产物、`history.db` / `knowledge.db` 运行数据已加入 `.gitignore`，不会提交到仓库。

## 📝 核心接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 前端首页 |
| POST | `/api/generate` | 生成文案（非流式） |
| POST | `/api/generate/stream` | 生成文案（SSE 流式） |
| POST | `/api/generate/refine` | 基于上一轮结果继续修改 |
| POST | `/api/rag/upload` | 上传文本并向量化到持久化知识库（支持多文档） |
| GET | `/api/rag/status` | 查看知识库文档数与片段数 |
| POST | `/api/rag/clear` | 清空知识库 |
| GET | `/api/history` | 查询最近生成历史 |
| POST | `/api/agent/run` | Agent 编排：规划 → 工具调用 → 生成 → 自评 → 自动修订 |

**请求体示例**：

```json
{
  "api_key": "sk-xxx",
  "intent": "1",
  "data": { "title": "GPT-5 发布", "content": "..." },
  "platforms": ["小红书", "抖音"],
  "length_desc": "约200字（中）",
  "search_key": "tvly-xxx"
}
```

## 🤖 Agent 工作流

`POST /api/agent/run` 面向自然语言目标，自动完成多阶段编排，并返回可观测的步骤 trace：

| 阶段 | 说明 |
|---|---|
| `plan` | 规划器 LLM 将目标拆解为意图、平台、搜索关键词与结构化素材；失败时自动降级 |
| `tools` | 按计划调用 Tavily 联网搜索与持久化 RAG 检索，失败自动跳过 |
| `generate` | 复用意图路由与 Prompt 工程生成多平台文案 |
| `critic` | 调用 `eval.py` 规则评分，从长度、AI 味等 5 个维度自评 |
| `revise` | 平均分低于 4.0 时自动修订，最多 2 轮，并重新评分 |

请求示例：

```json
{
  "api_key": "sk-xxx",
  "goal": "给一款 AI 写作工具写小红书和抖音推广文案",
  "search_key": "tvly-xxx",
  "platforms": ["小红书", "抖音"],
  "max_revisions": 1
}
```

返回包含 `plan`、`steps`（每步状态与细节）、`result`（最终文案）、`evaluation`（评分与问题）与 `revisions`（修订次数）。

---

## ✅ 测试与工程规范

```bash
# 安装开发依赖
pip install -r requirements-dev.txt

# 运行测试（含行覆盖率统计）
pytest
```

测试覆盖 JSON 解析、文本切块、余弦相似度、请求校验、搜索降级，以及 `/api/generate`、`/api/generate/stream`、`/api/generate/refine`、`/api/rag/*`、`/api/agent/run`、`/api/history` 等接口；所有外部 LLM / embedding 调用均已 mock，运行不产生费用。当前共 33 个用例，`pytest-cov` 行覆盖率约 72%。

推送到 `main` 或提交 PR 时，GitHub Actions 会自动运行同一套测试（见 `.github/workflows/test.yml`）。

## 📦 打包 exe

```bash
pip install pyinstaller
pyinstaller --onefile --add-data "frontend;frontend" --name AICopyStudio app.py
# 产物在 dist/AICopyStudio.exe
```

> Windows 用分号 `;` 分隔 `--add-data`；Linux/macOS 用冒号 `:`。
> 打包产物体积较大，建议上传到 GitHub Releases 作为附件，而非提交到仓库。

## 🔄 更新说明

版本记录见 [CHANGELOG.md](CHANGELOG.md)。

## 📄 License

[MIT License](LICENSE) © 2026 JNcc1
