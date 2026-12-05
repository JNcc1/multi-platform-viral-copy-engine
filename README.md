# AI 爆款文案工坊 · 多平台内容生成引擎

一个基于大语言模型（LLM）的多平台内容生成应用：用户选择「意图」→ 输入素材 → 自动生成适配**小红书 / 抖音 / B站 / 小黑盒**（可自定义）的爆款文案，并附带「引流标签」和「配图提示词」。支持联网搜索、多模型切换，可打包成单文件 exe 分发。

---

## ✨ 功能特性

### 已实现
- **意图路由（Intent Routing）**：4 个场景按需分流，动态组装不同 Prompt
  - ① AI 资讯/新闻 → 生成适配平台推文
  - ② AI 工具分享 → 清洗重写已有测评 / 自由生成
  - ③ AI 论文解读 → 正向见解 + 引导讨论
  - ④ App 运营推广 → 竞品对比 / 种草计划
- **提示词工程**：去 AI 味约束、多平台调性控制、结构化 JSON 输出、字数档位（短/中/长/自定义）
- **流式输出（SSE）**：`stream=True` 逐 token 生成，前端流式接收
- **多轮对话 / 上下文管理**：基于上一轮结果继续修改（refine）
- **RAG 知识库**：文档上传 → 切块 → embedding（智谱）→ 余弦相似度检索 → 增强生成
- **联网搜索增强**：接 Tavily API，意图 1/3 可先检索再生成（降级兜底）
- **多模型兼容**：OpenAI 兼容格式，支持 DeepSeek / 智谱 GLM 等
- **SQLite 历史记录**：生成结果持久化，可回溯
- **生成质量评测**：eval.py 规则化打分脚本
- **容器化部署**：Dockerfile + docker-compose
- **二次元风前端**：背景轮播、樱花/星光粒子、玻璃拟态 UI、响应式（手机可用）
- **API Key 安全**：前端注入、不落盘、不硬编码
- **单文件打包**：PyInstaller 打包 exe，免安装分发

---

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

**数据流**：前端填 API Key + 选意图 + 贴素材 → `POST /api/generate` → 后端按意图组装 System Prompt（含平台调性/字数/去AI味）→（可选）Tavily 检索补充 → 调用 LLM（OpenAI 兼容）→ 返回 JSON → 前端渲染各平台文案 + 标签 + 图文提示词。

---

## 🛠 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.8+ / FastAPI / Uvicorn / requests |
| 前端 | 原生 HTML / CSS / JavaScript（Canvas 粒子） |
| LLM | OpenAI 兼容 API（DeepSeek、智谱 GLM 等） |
| 搜索 | Tavily API |
| 打包 | PyInstaller |

---

## 📁 目录结构

```
.
├── app.py                 # FastAPI 后端（意图路由 + 生成 + 静态托管）
├── requirements.txt       # 依赖清单
├── README.md
├── frontend/              # 前端
│   ├── index.html
│   ├── style.css
│   ├── app.js
│   └── images/            # 背景图（bg1~bg6，可替换）
├── dist/                  # 打包产物
│   ├── AICopyStudio.exe        # DeepSeek 版
│   └── AICopyStudio_free.exe   # 智谱 GLM 免费版
└── *.spec                 # PyInstaller 打包配置
```

---

## 🚀 快速开始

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

---

## 🔑 配置说明

### 模型切换
编辑 `app.py` 顶部两行：

```python
API_BASE = "https://api.deepseek.com"              # DeepSeek
MODEL = "deepseek-chat"

# 或智谱 GLM（glm-4-flash 免费）
# API_BASE = "https://open.bigmodel.cn/api/paas/v4"
# MODEL = "glm-4-flash"
```

### API Key 获取
- **DeepSeek**：platform.deepseek.com → API Keys → 创建（`sk-` 开头）
- **智谱 GLM**：bigmodel.cn → 控制台 → API Keys（`id.secret` 格式）
- **Tavily**（可选，联网搜索）：tavily.com → Dashboard（`tvly-` 开头）

---

## 📦 打包 exe

```bash
pip install pyinstaller
pyinstaller --onefile --add-data "frontend;frontend" --name AICopyStudio app.py
# 产物在 dist/AICopyStudio.exe
```

> Windows 用分号 `;` 分隔 `--add-data`；Linux/macOS 用冒号 `:`。

---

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

---

## ✅ 测试与工程规范

```bash
# 安装开发依赖
pip install -r requirements-dev.txt

# 运行测试
pytest
```

测试覆盖 JSON 解析、文本切块、余弦相似度、请求校验，以及 `/api/generate`、`/api/generate/stream`、`/api/generate/refine`、`/api/rag/*`、`/api/history` 等接口。

推送到 `main` 或提交 PR 时，GitHub Actions 会自动运行同一套测试（见 `.github/workflows/test.yml`）。

---

## 🔄 更新说明

版本记录见 [CHANGELOG.md](CHANGELOG.md)。

---

## 📄 License

个人学习 / 演示项目。
