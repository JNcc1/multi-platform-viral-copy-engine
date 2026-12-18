# -*- coding: utf-8 -*-
"""
================================================================================
 多平台爆款文案生成引擎 —— FastAPI 后端
================================================================================

- 提供 POST /api/generate 接口：接收意图、素材、平台、长度，调用兼容 OpenAI 格式的大模型生成（默认智谱 GLM）。
- 托管前端静态文件（frontend/ 目录），实现前后端同源联调。
- API Key 由前端传入（不落盘、不写日志）。
- 全链路异步：LLM / 搜索 / embedding 均使用 httpx.AsyncClient，避免阻塞事件循环。
- RAG 知识库持久化到 SQLite，支持多文档管理，服务重启不丢失。

配置：支持通过环境变量或 .env 文件覆盖（见 .env.example）。

启动方式：
    pip install -r requirements.txt
    uvicorn app:app --host 0.0.0.0 --port 8000
    浏览器打开 http://127.0.0.1:8000
================================================================================
"""

import os
import re
import json
import sys
import time
import math
import sqlite3
import asyncio
import logging

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import List, Dict, Any

from eval import score_text

load_dotenv()


# 资源路径兼容：PyInstaller 打包成 exe 后，静态文件会解压到 sys._MEIPASS 临时目录
def resource_path(relative: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


# ============================================================================
# 配置（支持通过环境变量 / .env 覆盖）
# ============================================================================

API_BASE = os.getenv("API_BASE", "https://open.bigmodel.cn/api/paas/v4")
MODEL = os.getenv("MODEL", "glm-4-flash")
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "120"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
DEFAULT_PLATFORMS = ["小红书", "抖音", "B站", "小黑盒"]

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("aicopy")


def data_dir() -> str:
    """返回数据目录：打包成 exe 时指向 exe 所在目录，否则指向源码目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DATA_DIR = data_dir()


# ============================================================================
# 提示词（去AI味）
# ============================================================================

PERSONA = """你是一个真实、老练的社交媒体账号运营者（不是AI客服，不是新闻稿写手）。
你写出来的东西必须像真人随手发的内容，绝对禁止出现"AI味"。硬性铁律：

【去AI味铁律】
1. 禁用模板词：首先 / 其次 / 再次 / 最后 / 总而言之 / 综上所述 / 值得注意的是 / 不难发现 / 由此可见。
2. 禁止排比句堆砌，禁止每句话结构工整对称、字数对齐。
3. 禁止"不仅……而且……""既……又……""让我们一起""是不是很……""简直了"这类AI套话和万能感叹。
4. 少用破折号"——"和"：："的伪深度句式，少用"……"过度留白。
5. 不要每段都总结升华、强行拔高、喊口号。
6. 允许口语、倒装、语气词、轻微的错落和不完整句，像朋友聊天。
7. 观点要有个人色彩，可以表达喜欢 / 吐槽 / 踩坑，别一碗水端平装客观。
8. 别把同一个意思换三种说法重复一遍。"""

PLATFORM_STYLES = {
    "小红书": "像真实用户随手分享，情绪真实不过度夸张，标题可带1-2个emoji但别堆满；口语短段落、有真实使用场景和吐槽点，别每篇都喊'家人们'式口号。",
    "抖音": "像真人对着镜头说话的口播稿，短句、节奏快、开头有钩子但钩子要自然不套路，能直接照着念。",
    "B站": "硬核但有个人观点，可以吐槽、玩梗，逻辑清楚但不写论文腔，别用'首先其次最后'机械分点。",
    "小黑盒": "贴吧/游戏社区老哥口气，直接、有互动、有观点，不端着，引导评论区讨论。",
}
GENERIC_STYLE = "贴近该平台主流用户的真实说话方式，口语化、有个人观点，别端着、别喊口号。"

INTENT_TASKS = {
    "1": "任务：把用户提供的AI资讯/新闻改写成适配目标平台的爆款文案。"
         "抓资讯里最能引发讨论或争议的点，转成普通用户听得懂、有真实感受的话，"
         "带出'这跟普通人有啥关系、值不值得关注'，不要平铺直叙复述新闻。",

    "2": "任务：分享好用的AI工具。"
         "若用户提供了已发布的测评内容，请对它做'清洗重写'——保留核心信息、卖点、结论和大致结构，"
         "但换真人表达、避免照抄、意思大致一致。若没有测评内容，就根据工具信息合理自由生成一篇真实感的测评分享。"
         "要突出'具体好在哪、适合谁、怎么用'，有真实使用场景，可以提小缺点显得真实，别一味夸。",

    "3": "任务：把用户提供的AI相关论文/摘要转成面向大众的爆款文案。"
         "先提炼论文核心结论与亮点，用大白话讲清楚'发现了什么、跟普通人有啥关系'，"
         "做正向、积极的解读，并自然邀请读者在评论区讨论。"
         "若用户给了参考文章/背景资料优先结合，否则就基于论文内容本身。",

    "4": "任务：为某个app写运营推广内容。"
         "若用户提供了竞品列表，写'对比种草'文案，突出本app相对竞品的真实优势，客观不恶意拉踩；"
         "若竞品为空，写'种草计划'，对该app做实测/分析，突出体验和吸引点。"
         "要真实测评感、有具体使用场景和细节，不喊空口号。",
}


# ============================================================================
# 工具函数
# ============================================================================


def extract_json(text: str) -> dict:
    if not text:
        raise ValueError("模型返回内容为空")
    cleaned = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)\s*```", cleaned, re.DOTALL)
    if fenced:
        cleaned = fenced.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(cleaned[start:end + 1])
        except json.JSONDecodeError as e:
            raise ValueError(f"无法解析模型返回的 JSON: {e}") from e
    raise ValueError("返回内容中未找到合法的 JSON 对象")


def build_system_prompt(intent: str, platforms: List[str], length_desc: str) -> str:
    style_lines = [f"- {p}：{PLATFORM_STYLES.get(p, GENERIC_STYLE)}" for p in platforms]
    style_block = "\n".join(style_lines)
    platform_names = "、".join(platforms)
    return f"""{PERSONA}

{INTENT_TASKS[intent]}

【平台调性】针对下面每个平台分别写，严格区分：
{style_block}

【长度要求】每个平台文案的目标长度为：{length_desc}，请严格控制在该字数范围内。

【输出格式】必须且只能返回一个合法 JSON 对象（使用标准英文双引号，不要 Markdown 代码块、不要任何多余文字）。
JSON 的键 = 下面每个平台名 + 两个固定键：
- 每个平台名（{platform_names}）对应该平台的文案字符串。
- "引流标签"：推荐发布时打上的话题/引流标签，用 # 号列出，贴合内容与平台调性。
- "图文提示词"：推荐用于生成配图/封面图的 AI 绘图提示词（中文，描述画面主体、风格、氛围、色调）。
"""


def build_user_prompt(intent: str, data: Dict[str, Any], search_text: str = "") -> str:
    if intent == "1":
        title = (data.get("title") or "").strip()
        content = (data.get("content") or "").strip()
        heading = title or "最新 AI 资讯"
        if search_text:
            parts = [f"【联网搜索到的最新资讯（标题+摘要）】\n{search_text}"]
            if content:
                parts.append(f"【用户补充的资讯原文】\n{content}")
            return f"【主题/标题】\n{heading}\n\n" + "\n\n".join(parts)
        return f"【标题】\n{heading}\n\n【资讯原文/内容】\n{content}"
    if intent == "2":
        review = (data.get("review") or "").strip() or "（未提供，请合理自由生成）"
        return (f"【AI工具名称】\n{data.get('name', '') or '（未命名工具）'}\n\n"
                f"【工具介绍/功能信息】\n{data.get('info', '')}\n\n"
                f"【已有测评内容（可空）】\n{review}")
    if intent == "3":
        ref = search_text or (data.get("ref") or "").strip() or "（未提供，请基于论文内容本身）"
        return (f"【论文标题】\n{data.get('title', '') or '（无标题）'}\n\n"
                f"【论文摘要/正文】\n{data.get('content', '')}\n\n"
                f"【参考文章/背景资料（联网搜索或手动提供）】\n{ref}")
    # intent == "4"
    competitors = (data.get("competitors") or "").strip() or "（为空，按『种草计划』：只对该 App 做实测分析并种草）"
    return f"【要运营的 App】\n{data.get('app', '')}\n\n【对比竞品（空格分隔，可空）】\n{competitors}"


# ============================================================================
# LLM 调用层（异步）
# ============================================================================

def _llm_headers(api_key: str) -> dict:
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


def _llm_payload(system_prompt: str, user_prompt: str, stream: bool = False) -> dict:
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.9,
        "response_format": {"type": "json_object"},
    }
    if stream:
        payload["stream"] = True
    return payload


async def call_llm(api_key: str, system_prompt: str, user_prompt: str) -> dict:
    url = f"{API_BASE}/chat/completions"
    last_error = None
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                resp = await client.post(
                    url,
                    headers=_llm_headers(api_key),
                    json=_llm_payload(system_prompt, user_prompt),
                )
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            return extract_json(content)
        except Exception as e:  # noqa: BLE001
            last_error = e
            if attempt < 2:
                await asyncio.sleep(2 ** attempt)
                continue

    raise RuntimeError(f"调用模型失败（已重试 2 次）：{last_error}")


async def call_llm_stream(api_key: str, system_prompt: str, user_prompt: str):
    """流式调用 LLM，逐段 yield 生成内容（用于 SSE 逐字输出）。"""
    url = f"{API_BASE}/chat/completions"
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        async with client.stream(
            "POST",
            url,
            headers=_llm_headers(api_key),
            json=_llm_payload(system_prompt, user_prompt, stream=True),
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line:
                    continue
                if not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    chunk = json.loads(data_str)
                except json.JSONDecodeError:
                    continue
                delta = chunk.get("choices", [{}])[0].get("delta", {})
                content = delta.get("content", "")
                if content:
                    yield content


# ============================================================================
# Tavily 联网搜索
# ============================================================================

TAVILY_API = "https://api.tavily.com/search"


async def search_tavily(api_key: str, query: str, max_results: int = 5) -> list:
    """调用 Tavily 搜索，返回 results 列表（每项含 title / url / content 摘要）。"""
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        resp = await client.post(
            TAVILY_API,
            json={
                "api_key": api_key,
                "query": query,
                "max_results": max_results,
                "search_depth": "basic",
            },
        )
    resp.raise_for_status()
    data = resp.json()
    return data.get("results", []) or []


def format_search_results(results: list) -> str:
    """把搜索结果格式化成「标题 + 摘要」文本，供模型参考。"""
    lines = []
    for i, r in enumerate(results, 1):
        title = (r.get("title") or "").strip()
        content = (r.get("content") or "").strip()
        if not title and not content:
            continue
        lines.append(f"{i}. {title}\n   {content}")
    return "\n".join(lines)


def build_search_query(intent: str, data: Dict[str, Any]) -> str:
    """根据意图构造搜索关键词。"""
    if intent == "1":
        q = (data.get("search_query") or data.get("title") or "").strip()
        return q or "AI 最新资讯 新闻"
    if intent == "3":
        q = (data.get("title") or "").strip()
        return q or (data.get("content") or "").strip()[:60] or "AI 论文"
    return ""


# ============================================================================
# RAG 知识库（SQLite 持久化向量检索）
# ============================================================================

EMBEDDING_API = "https://open.bigmodel.cn/api/paas/v4/embeddings"
EMBEDDING_MODEL = "embedding-2"
RAG_DB = os.path.join(DATA_DIR, "knowledge.db")


def _connect_rag():
    conn = sqlite3.connect(RAG_DB)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS rag_docs ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, created_at TEXT)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS rag_chunks ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, doc_id INTEGER, text TEXT, embedding TEXT)"
    )
    return conn


def _add_document(name: str, chunks: list) -> int:
    conn = _connect_rag()
    cur = conn.execute(
        "INSERT INTO rag_docs (name, created_at) VALUES (?, ?)",
        (name, time.strftime("%Y-%m-%d %H:%M:%S")),
    )
    doc_id = cur.lastrowid
    conn.executemany(
        "INSERT INTO rag_chunks (doc_id, text, embedding) VALUES (?, ?, ?)",
        [(doc_id, text, json.dumps(vec)) for text, vec in chunks],
    )
    conn.commit()
    conn.close()
    return doc_id


def _load_chunks() -> list:
    conn = _connect_rag()
    rows = conn.execute("SELECT text, embedding FROM rag_chunks").fetchall()
    conn.close()
    return [{"text": t, "embedding": json.loads(e)} for t, e in rows]


def _rag_stats() -> dict:
    conn = _connect_rag()
    doc_count = conn.execute("SELECT COUNT(*) FROM rag_docs").fetchone()[0]
    chunk_count = conn.execute("SELECT COUNT(*) FROM rag_chunks").fetchone()[0]
    conn.close()
    return {"documents": doc_count, "chunks": chunk_count}


def _clear_rag():
    conn = _connect_rag()
    conn.execute("DELETE FROM rag_chunks")
    conn.execute("DELETE FROM rag_docs")
    conn.commit()
    conn.close()


async def get_embedding(api_key: str, text: str) -> list:
    """调用智谱 embedding 接口，返回向量。"""
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        resp = await client.post(
            EMBEDDING_API,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": EMBEDDING_MODEL, "input": text},
        )
    resp.raise_for_status()
    data = resp.json()
    return data["data"][0]["embedding"]


def cosine_similarity(a: list, b: list) -> float:
    """纯 Python 余弦相似度，避免引入 numpy。"""
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb) if na and nb else 0.0


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 80) -> list:
    """把长文本切成带重叠的片段。"""
    text = (text or "").strip()
    if not text:
        return []
    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_size, n)
        chunks.append(text[start:end])
        if end >= n:
            break
        start = end - overlap
    return chunks


async def retrieve(api_key: str, query: str, top_k: int = 3) -> str:
    """检索知识库中与 query 最相关的 top_k 个片段。"""
    chunks = _load_chunks()
    if not chunks or not query:
        return ""
    try:
        q_vec = await get_embedding(api_key, query)
    except Exception:  # noqa: BLE001
        return ""
    scored = [(cosine_similarity(q_vec, c["embedding"]), c["text"]) for c in chunks]
    scored.sort(key=lambda x: x[0], reverse=True)
    top = [t for _, t in scored[:top_k]]
    return "\n\n".join(f"【知识库片段 {i + 1}】\n{t}" for i, t in enumerate(top))


def build_rag_query(intent: str, data: Dict[str, Any]) -> str:
    """构造用于知识库检索的 query。"""
    q = build_search_query(intent, data)
    if q and q not in ("AI 最新资讯 新闻", "AI 论文"):
        return q
    content = (data.get("content") or "").strip()
    return content[:200] if content else ""


# ============================================================================
# SQLite 历史记录
# ============================================================================

HISTORY_DB = os.path.join(DATA_DIR, "history.db")


def _connect_history():
    conn = sqlite3.connect(HISTORY_DB)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS history ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "created_at TEXT, intent TEXT, platforms TEXT, result TEXT)"
    )
    return conn


def save_history(intent: str, platforms: list, result: dict):
    try:
        conn = _connect_history()
        conn.execute(
            "INSERT INTO history (created_at, intent, platforms, result) VALUES (?, ?, ?, ?)",
            (time.strftime("%Y-%m-%d %H:%M:%S"), intent,
             json.dumps(platforms, ensure_ascii=False),
             json.dumps(result, ensure_ascii=False)),
        )
        conn.commit()
        conn.close()
    except Exception:  # noqa: BLE001 历史记录失败不影响主流程
        pass


# ============================================================================
# FastAPI 应用
# ============================================================================

app = FastAPI(
    title="多平台爆款文案生成引擎",
    description="基于大语言模型的多平台内容生成 API（意图路由 + 联网搜索 + RAG + 流式输出）",
    version="0.5.0",
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    logger.info("%s %s %s %.3fs", request.method, request.url.path, response.status_code, elapsed)
    return response


class GenerateRequest(BaseModel):
    api_key: str
    intent: str
    data: Dict[str, Any] = {}
    platforms: List[str] = Field(default_factory=lambda: list(DEFAULT_PLATFORMS))
    length_desc: str = "约200字（中）"
    search_key: str = ""


async def prepare_generation(req: GenerateRequest):
    """校验 + 联网搜索 + RAG 检索 + 组装 prompt，返回 (platforms, system_prompt, user_prompt)。"""
    if req.intent not in ("1", "2", "3", "4"):
        raise HTTPException(status_code=400, detail="无效的意图序号")

    if not req.api_key or not req.api_key.strip():
        raise HTTPException(status_code=400, detail="API Key 不能为空")

    platforms = [p for p in req.platforms if p and str(p).strip()] or list(DEFAULT_PLATFORMS)

    # 联网搜索（意图 1 / 3，且填了搜索 Key 时）
    search_text = ""
    search_key = (req.search_key or "").strip()
    if search_key and req.intent in ("1", "3"):
        query = build_search_query(req.intent, req.data)
        if query:
            try:
                results = await search_tavily(search_key, query, 5)
                search_text = format_search_results(results)
            except Exception:  # noqa: BLE001 搜索失败降级，不阻断整体流程
                logger.warning("Tavily 搜索失败，已降级", exc_info=True)
                search_text = ""

    # 意图1 既没贴内容也没搜到东西时，给出友好提示
    if req.intent == "1" and not (req.data.get("content") or "").strip() and not search_text:
        raise HTTPException(status_code=400, detail="请粘贴资讯内容，或填写搜索 Key 以联网获取最新资讯")

    # RAG 检索（知识库非空时）
    rag_text = ""
    if _rag_stats()["chunks"] > 0:
        rag_query = build_rag_query(req.intent, req.data)
        if rag_query:
            rag_text = await retrieve(req.api_key.strip(), rag_query, 3)

    system_prompt = build_system_prompt(req.intent, platforms, req.length_desc)
    user_prompt = build_user_prompt(req.intent, req.data, search_text)
    if rag_text:
        user_prompt += f"\n\n【参考知识库资料（请优先结合）】\n{rag_text}"
    return platforms, system_prompt, user_prompt


@app.post("/api/generate")
async def generate(req: GenerateRequest):
    platforms, system_prompt, user_prompt = await prepare_generation(req)
    try:
        result = await call_llm(req.api_key.strip(), system_prompt, user_prompt)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
    save_history(req.intent, platforms, result)
    return {"platforms": platforms, "result": result}


@app.post("/api/generate/stream")
async def generate_stream(req: GenerateRequest):
    _platforms, system_prompt, user_prompt = await prepare_generation(req)

    async def event_stream():
        try:
            async for piece in call_llm_stream(req.api_key.strip(), system_prompt, user_prompt):
                yield f"data: {json.dumps({'delta': piece}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:  # noqa: BLE001
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


# ============================================================================
# 多轮对话 / 上下文管理（基于上一轮结果继续修改）
# ============================================================================

def build_refine_system_prompt(platforms: list, length_desc: str) -> str:
    style_lines = [f"- {p}：{PLATFORM_STYLES.get(p, GENERIC_STYLE)}" for p in platforms]
    style_block = "\n".join(style_lines)
    platform_names = "、".join(platforms)
    return f"""{PERSONA}

任务：用户会给你一份之前生成的多平台文案（JSON 格式）和一条修改意见。
请严格按修改意见调整文案，未涉及的部分保持原样，然后重新输出完整结果。

【平台调性】针对下面每个平台分别写，严格区分：
{style_block}

【长度要求】每个平台文案的目标长度为：{length_desc}，请严格控制。

【输出格式】必须且只能返回一个合法 JSON 对象（使用标准英文双引号，不要 Markdown 代码块、不要任何多余文字）。
JSON 的键 = 下面每个平台名 + 两个固定键：
- 每个平台名（{platform_names}）对应该平台修改后的文案字符串。
- "引流标签"：推荐发布时打上的话题/引流标签，用 # 号列出。
- "图文提示词"：推荐用于生成配图/封面图的 AI 绘图提示词（中文）。
"""


class RefineRequest(BaseModel):
    api_key: str
    previous_result: str
    feedback: str
    platforms: List[str] = Field(default_factory=lambda: list(DEFAULT_PLATFORMS))
    length_desc: str = "约200字（中）"


@app.post("/api/generate/refine")
async def refine(req: RefineRequest):
    if not req.api_key or not req.api_key.strip():
        raise HTTPException(status_code=400, detail="API Key 不能为空")
    if not req.feedback or not req.feedback.strip():
        raise HTTPException(status_code=400, detail="修改意见不能为空")

    platforms = [p for p in req.platforms if p and str(p).strip()] or list(DEFAULT_PLATFORMS)
    system_prompt = build_refine_system_prompt(platforms, req.length_desc)
    user_prompt = f"【上一轮生成结果】\n{req.previous_result}\n\n【修改意见】\n{req.feedback}"

    try:
        result = await call_llm(req.api_key.strip(), system_prompt, user_prompt)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e

    save_history("refine", platforms, result)
    return {"platforms": platforms, "result": result}


# ============================================================================
# RAG 知识库接口
# ============================================================================

class RagUploadRequest(BaseModel):
    api_key: str
    text: str
    name: str = ""


@app.post("/api/rag/upload")
async def rag_upload(req: RagUploadRequest):
    if not req.api_key or not req.api_key.strip():
        raise HTTPException(status_code=400, detail="API Key 不能为空")
    if not req.text or not req.text.strip():
        raise HTTPException(status_code=400, detail="知识库内容不能为空")

    chunks = chunk_text(req.text)
    if not chunks:
        raise HTTPException(status_code=400, detail="知识库内容为空")

    embedded = []
    errors = 0
    for ch in chunks:
        try:
            vec = await get_embedding(req.api_key.strip(), ch)
            embedded.append((ch, vec))
        except Exception:  # noqa: BLE001
            errors += 1

    if not embedded:
        raise HTTPException(status_code=500, detail="知识库向量化失败，请确认 embedding 接口可用（智谱 embedding-2）")

    name = (req.name or "").strip() or f"文档 {time.strftime('%m-%d %H:%M:%S')}"
    doc_id = _add_document(name, embedded)
    stats = _rag_stats()
    return {"doc_id": doc_id, "chunks": len(embedded), "errors": errors, **stats}


@app.get("/api/rag/status")
def rag_status():
    stats = _rag_stats()
    return {"count": stats["chunks"], "documents": stats["documents"]}


@app.post("/api/rag/clear")
def rag_clear():
    _clear_rag()
    return {"count": 0, "documents": 0}


@app.get("/api/history")
def history(limit: int = 20):
    """返回最近生成历史（SQLite）。"""
    try:
        conn = _connect_history()
        rows = conn.execute(
            "SELECT id, created_at, intent, platforms, result FROM history ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        conn.close()
    except Exception:  # noqa: BLE001
        rows = []
    return {
        "items": [
            {
                "id": r[0],
                "created_at": r[1],
                "intent": r[2],
                "platforms": json.loads(r[3]) if r[3] else [],
                "result": json.loads(r[4]) if r[4] else {},
            }
            for r in rows
        ]
    }


# ============================================================================
# Agent 编排（Plan → Tools → Generate → Critic → Revise）
# ============================================================================

AGENT_PLANNER_PROMPT = """你是内容运营 Agent 的「规划器」。根据用户目标，判断最合适的意图序号，并提取结构化素材。

意图序号：
1 = AI 资讯/新闻
2 = AI 工具分享
3 = AI 论文解读
4 = App 运营推广

只返回一个合法 JSON 对象，不要任何多余文字：
{
  "intent": "1|2|3|4",
  "search_query": "联网搜索关键词，没有则空字符串",
  "platforms": ["小红书", "抖音"],
  "data": { ... }
}

data 字段按意图填写：
- 意图 1：title, content
- 意图 2：name, info, review
- 意图 3：title, content, ref
- 意图 4：app, competitors
用户目标未提供足够素材时，可基于目标合理整理关键信息，但不要编造具体数据。
platforms 未指定时使用 ["小红书", "抖音", "B站", "小黑盒"]。
"""

AGENT_REVISE_THRESHOLD = 4.0


class AgentRequest(BaseModel):
    api_key: str
    goal: str
    search_key: str = ""
    platforms: List[str] = Field(default_factory=lambda: list(DEFAULT_PLATFORMS))
    length_desc: str = "约200字（中）"
    max_revisions: int = 1


def _fallback_plan(req: AgentRequest) -> dict:
    goal = req.goal.strip()
    return {
        "intent": "2",
        "search_query": "",
        "platforms": list(req.platforms),
        "data": {"name": goal[:40], "info": goal},
    }


def _normalize_plan(raw: dict, req: AgentRequest) -> dict:
    intent = str(raw.get("intent", "2"))
    if intent not in ("1", "2", "3", "4"):
        intent = "2"
    raw_platforms = raw.get("platforms")
    if not isinstance(raw_platforms, list):
        raw_platforms = req.platforms
    platforms = [str(p).strip() for p in raw_platforms if p and str(p).strip()]
    data = raw.get("data") if isinstance(raw.get("data"), dict) else {}
    return {
        "intent": intent,
        "search_query": (raw.get("search_query") or "").strip(),
        "platforms": platforms or list(DEFAULT_PLATFORMS),
        "data": data,
    }


def evaluate_result(result: dict) -> dict:
    """使用 eval.py 的规则化评分对生成结果做 Critic 评估。"""
    scores = {}
    issues = []
    for key, val in result.items():
        if key in ("引流标签", "图文提示词"):
            continue
        if isinstance(val, str) and val.strip():
            score, item_issues = score_text(val)
            scores[key] = score
            for issue in item_issues:
                issues.append(f"{key}：{issue}")
    average = round(sum(scores.values()) / len(scores), 2) if scores else 0.0
    return {"average": average, "scores": scores, "issues": issues}


async def run_agent(req: AgentRequest) -> dict:
    """Plan → Tools → Generate → Critic → Revise 的多阶段 Agent 工作流。"""
    if not req.api_key or not req.api_key.strip():
        raise HTTPException(status_code=400, detail="API Key 不能为空")
    if not req.goal or not req.goal.strip():
        raise HTTPException(status_code=400, detail="目标不能为空")

    api_key = req.api_key.strip()
    steps = []

    # Step 1: Plan（规划器）
    try:
        raw_plan = await call_llm(api_key, AGENT_PLANNER_PROMPT, f"【用户目标】\n{req.goal.strip()}")
        plan = _normalize_plan(raw_plan, req)
        steps.append({
            "step": "plan",
            "status": "ok",
            "detail": {
                "intent": plan["intent"],
                "platforms": plan["platforms"],
                "search_query": plan["search_query"],
            },
        })
    except Exception as e:  # noqa: BLE001
        plan = _fallback_plan(req)
        steps.append({"step": "plan", "status": "fallback", "detail": {"reason": str(e)}})

    intent = plan["intent"]
    platforms = plan["platforms"]

    # Step 2: Tools（联网搜索 + RAG 检索）
    search_text = ""
    search_status = "skipped"
    search_key = (req.search_key or "").strip()
    if search_key and plan["search_query"]:
        try:
            results = await search_tavily(search_key, plan["search_query"], 5)
            search_text = format_search_results(results)
            search_status = "ok"
        except Exception:  # noqa: BLE001
            search_status = "fallback"
            logger.warning("Agent 联网搜索失败，已降级", exc_info=True)

    rag_text = ""
    rag_status = "skipped"
    if _rag_stats()["chunks"] > 0:
        rag_query = build_rag_query(intent, plan["data"])
        if rag_query:
            rag_text = await retrieve(api_key, rag_query, 3)
            rag_status = "ok" if rag_text else "fallback"
    steps.append({"step": "tools", "status": "ok", "detail": {"search": search_status, "rag": rag_status}})

    # 意图 1 且既无内容、又无搜索结果时，自动降级为工具分享意图，避免空素材生成
    if intent == "1" and not (plan["data"].get("content") or "").strip() and not search_text:
        intent = "2"
        plan["data"] = {"name": req.goal.strip()[:40], "info": req.goal.strip()}
        steps.append({"step": "plan_adjust", "status": "fallback", "detail": {"reason": "意图1缺少素材，转为工具分享"}})

    # Step 3: Generate（生成）
    system_prompt = build_system_prompt(intent, platforms, req.length_desc)
    user_prompt = build_user_prompt(intent, plan["data"], search_text)
    if rag_text:
        user_prompt += f"\n\n【参考知识库资料（请优先结合）】\n{rag_text}"
    try:
        result = await call_llm(api_key, system_prompt, user_prompt)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
    steps.append({"step": "generate", "status": "ok", "detail": {"intent": intent, "platforms": platforms}})

    # Step 4: Critic（规则化自评）
    evaluation = evaluate_result(result)
    steps.append({"step": "critic", "status": "ok", "detail": evaluation})

    # Step 5: Revise（自评低于阈值时自动修订，最多 2 次）
    revisions = 0
    max_revisions = max(0, min(req.max_revisions, 2))
    while evaluation["average"] < AGENT_REVISE_THRESHOLD and revisions < max_revisions:
        if evaluation["issues"]:
            feedback = "请针对以下问题改进：" + "；".join(evaluation["issues"])
        else:
            feedback = "请整体再优化得更自然、更像真人分享。"
        refine_system = build_refine_system_prompt(platforms, req.length_desc)
        refine_user = (
            f"【上一轮生成结果】\n{json.dumps(result, ensure_ascii=False)}\n\n"
            f"【修改意见】\n{feedback}"
        )
        try:
            revised = await call_llm(api_key, refine_system, refine_user)
        except Exception as e:  # noqa: BLE001
            steps.append({"step": "revise", "status": "fallback", "detail": {"reason": str(e)}})
            break
        result = revised
        evaluation = evaluate_result(result)
        revisions += 1
        steps.append({
            "step": "revise",
            "status": "ok",
            "detail": {"revision": revisions, "evaluation": evaluation},
        })

    save_history("agent", platforms, result)
    return {
        "plan": plan,
        "steps": steps,
        "result": result,
        "evaluation": evaluation,
        "revisions": revisions,
    }


@app.post("/api/agent/run")
async def agent_run(req: AgentRequest):
    """Agent 编排入口：规划 → 工具调用 → 生成 → 自评 → 自动修订。"""
    return await run_agent(req)


# ============================================================================
# 静态托管
# ============================================================================

FRONTEND_DIR = resource_path("frontend")

if os.path.isdir(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

    @app.get("/")
    def index():
        return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


# ============================================================================
# 直接运行入口（PyCharm 里右键 Run 本文件即可启动服务）
# ============================================================================

if __name__ == "__main__":
    import uvicorn

    # host=0.0.0.0 让局域网内手机也能访问；只想本机访问可改成 127.0.0.1
    # 若 8000 端口被占用，改成其他端口（如 8001）
    uvicorn.run(app, host="0.0.0.0", port=8000)
