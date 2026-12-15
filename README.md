# AI 爆款文案工坊 · 多平台内容生成引擎

> 一次输入，多平台分发。基于大语言模型（LLM）的内容生成应用：选择「意图」→ 输入素材 → 自动生成适配 **小红书 / 抖音 / B站 / 小黑盒**（可自定义）的爆款文案，并附带「引流标签」与「配图提示词」。支持联网搜索、多模型切换与单文件 exe 分发。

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
- **流式输出（SSE）**：`stream=True` 逐 token 生成，前端流式接收
- **多轮对话 / 上下文管理**：基于上一轮结果继续修改（refine）
- **RAG 知识库**：文档上传 → 切块 → embedding（智谱）→ 余弦相似度检索 → 增强生成
- **联网搜索增强**：接入 Tavily API，意图 1/3 可先检索再生成（失败自动降级）
- **多模型兼容**：OpenAI 兼容格式，支持 DeepSeek / 智谱 GLM 等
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

    subgraph 后端["后端（FastAPI · app.py）"]
        API["/api/generate"]
        ROUTER["意图路由 & Prompt 组装"]
        SEARCH["Tavily 联网搜索"]
        LLM["LLM 调用层"]
    end

    subgraph 外部["外部服务"]
        MODEL["LLM API<br/>(DeepSeek / 智谱 GLM)"]
        TAVILY["Tavily 搜索 API"]
    end

    UI --> API
    FORM --> API
    API --> ROUTER
    ROUTER --> SEARCH
    ROUTER --> LLM
    SEARCH --> TAVILY
    LLM --> MODEL
    API --> RESULT
```

**数据流**：前端填 API Key + 选意图 + 贴素材 → `POST /api/generate` → 后端按意图组装 System Prompt（含平台调性/字数/去 AI 味）→（可选）Tavily 检索补充 → 调用 LLM（OpenAI 兼容）→ 返回 JSON → 前端渲染各平台文案 + 标签 + 图文提示词。

## 🛠 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.8+ / FastAPI / Uvicorn / requests |
| 前端 | 原生 HTML / CSS / JavaScript（Canvas 粒子） |
| LLM | OpenAI 兼容 API（DeepSeek、智谱 GLM 等） |
| 搜索 | Tavily API |
| 测试 | pytest / FastAPI TestClient |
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

编辑 `app.py` 顶部两行。默认使用智谱 GLM（`glm-4-flash` 免费）：

```python
API_BASE = "https://open.bigmodel.cn/api/paas/v4"
MODEL = "glm-4-flash"

# 或 DeepSeek
# API_BASE = "https://api.deepseek.com"
# MODEL = "deepseek-chat"
```

### API Key 获取

- **智谱 GLM**：bigmodel.cn → 控制台 → API Keys（`id.secret` 格式）
- **DeepSeek**：platform.deepseek.com → API Keys → 创建（`sk-` 开头）
- **Tavily**（可选，联网搜索）：tavily.com → Dashboard（`tvly-` 开头）

## 📁 目录结构

```
.
├── app.py                 # FastAPI 后端（意图路由 + 生成 + 静态托管）
├── eval.py                # 生成质量规则化评测脚本
├── requirements.txt       # 运行依赖
├── requirements-dev.txt   # 开发与测试依赖
├── pytest.ini             # pytest 配置
├── Dockerfile
├── docker-compose.yml
├── CHANGELOG.md           # 版本更新说明
├── CONTRIBUTING.md        # 贡献指南
├── LICENSE                # MIT 许可
├── .editorconfig          # 编辑器风格规范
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

> `dist/` 打包产物与 `history.db` 运行数据已加入 `.gitignore`，不会提交到仓库。

## 📝 核心接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 前端首页 |
| POST | `/api/generate` | 生成文案（非流式） |
| POST | `/api/generate/stream` | 生成文案（SSE 流式） |
| POST | `/api/generate/refine` | 基于上一轮结果继续修改 |
| POST | `/api/rag/upload` | 上传文本并向量化到内存知识库 |
| GET | `/api/rag/status` | 查看知识库片段数 |
| POST | `/api/rag/clear` | 清空知识库 |
| GET | `/api/history` | 查询最近生成历史 |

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

## ✅ 测试与工程规范

```bash
# 安装开发依赖
pip install -r requirements-dev.txt

# 运行测试
pytest
```

测试覆盖 JSON 解析、文本切块、余弦相似度、请求校验，以及 `/api/generate`、`/api/generate/stream`、`/api/generate/refine`、`/api/rag/*`、`/api/history` 等接口。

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
