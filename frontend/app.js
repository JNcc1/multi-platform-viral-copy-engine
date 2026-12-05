/* =====================================================================
 * AI 爆款文案工坊 —— 前端交互
 * ===================================================================== */
(function () {
  "use strict";

  // ---------------- 背景轮播 ----------------
  // 把图片丢进 frontend/images/ 即可自动轮播；此数组为默认顺序。
  // 若某张加载失败会自动跳过；全部失败则回退到 CSS 渐变背景。
  const BG_IMAGES = [
    "/static/images/bg1.png",
    "/static/images/bg2.png",
    "/static/images/bg3.png",
    "/static/images/bg4.png",
    "/static/images/bg5.png",
    "/static/images/bg6.png",
  ];

  const bgCarousel = document.getElementById("bgCarousel");
  let slides = [];

  function buildCarousel() {
    bgCarousel.innerHTML = "";
    const loaded = [];
    BG_IMAGES.forEach((src, i) => {
      const img = new Image();
      img.onload = () => {
        const div = document.createElement("div");
        div.className = "bg-slide";
        div.style.backgroundImage = `url("${src}")`;
        bgCarousel.appendChild(div);
        loaded.push(div);
        if (loaded.length === 1) div.classList.add("active");
      };
      img.onerror = () => { /* 跳过缺失图 */ };
      img.src = src;
    });
    slides = loaded;
  }

  let slideIndex = 0;
  setInterval(() => {
    if (slides.length < 2) return;
    slides[slideIndex].classList.remove("active");
    slideIndex = (slideIndex + 1) % slides.length;
    slides[slideIndex].classList.add("active");
  }, 6000);

  buildCarousel();

  // ---------------- 粒子特效（樱花 + 星光） ----------------
  const canvas = document.getElementById("particles");
  const ctx = canvas.getContext("2d");
  let particles = [];
  let W, H;

  function resize() {
    W = canvas.width = window.innerWidth;
    H = canvas.height = window.innerHeight;
  }
  window.addEventListener("resize", resize);
  resize();

  function makeParticle() {
    const isStar = Math.random() < 0.55;
    return {
      x: Math.random() * W,
      y: Math.random() * H,
      r: isStar ? Math.random() * 1.4 + 0.4 : Math.random() * 4 + 3,
      vy: isStar ? Math.random() * 0.3 + 0.1 : Math.random() * 0.9 + 0.4,
      vx: Math.random() * 0.5 - 0.25,
      sway: Math.random() * Math.PI * 2,
      isStar,
      hue: isStar ? 220 : Math.random() < 0.5 ? 330 : 300,
    };
  }
  for (let i = 0; i < 70; i++) particles.push(makeParticle());

  function drawParticles() {
    ctx.clearRect(0, 0, W, H);
    particles.forEach((p) => {
      p.y += p.vy;
      p.x += p.vx + Math.sin(p.sway) * 0.4;
      p.sway += 0.01;
      if (p.y > H + 10) { p.y = -10; p.x = Math.random() * W; }
      if (p.x > W + 10) p.x = -10;
      if (p.x < -10) p.x = W + 10;

      if (p.isStar) {
        ctx.fillStyle = `hsla(${p.hue}, 80%, 85%, ${0.4 + Math.random() * 0.4})`;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fill();
      } else {
        // 樱花花瓣：粉色椭圆
        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(p.sway);
        ctx.fillStyle = `hsla(${p.hue}, 90%, 78%, 0.75)`;
        ctx.beginPath();
        ctx.ellipse(0, 0, p.r, p.r * 0.55, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }
    });
    requestAnimationFrame(drawParticles);
  }
  drawParticles();

  // ---------------- 意图选择 ----------------
  const intentGrid = document.getElementById("intentGrid");
  const formCard = document.getElementById("formCard");
  const configCard = document.getElementById("configCard");
  const generateBtn = document.getElementById("generateBtn");
  const formFields = document.getElementById("formFields");
  const statusEl = document.getElementById("status");
  const resultCard = document.getElementById("resultCard");
  const resultEl = document.getElementById("result");

  let currentIntent = null;

  const INTENT_FIELDS = {
    1: [
      { key: "title", label: "资讯标题 / 主题（可空）", type: "text", ph: "可选；填了搜索 Key 时会作为搜索词" },
      { key: "search_query", label: "搜索关键词（可空）", type: "text", ph: "如「GPT-5 发布」；留空则用标题或默认搜最新 AI 资讯" },
      { key: "content", label: "资讯正文内容（可空）", type: "textarea", ph: "粘贴资讯正文；填了搜索 Key 也可留空，自动联网获取" },
    ],
    2: [
      { key: "name", label: "AI 工具名称", type: "text", ph: "例如：ChatGPT、Midjourney…" },
      { key: "info", label: "工具介绍 / 功能信息", type: "textarea", ph: "粘贴工具的功能、特点…", required: true },
      { key: "review", label: "已有测评内容（可空，留空则自由生成）", type: "textarea", ph: "粘贴要清洗重写的测评帖，没有就留空…" },
    ],
    3: [
      { key: "title", label: "论文标题（可空）", type: "text", ph: "可选" },
      { key: "content", label: "论文摘要 / 正文", type: "textarea", ph: "粘贴论文摘要或正文…", required: true },
      { key: "ref", label: "参考文章 / 背景资料（可空）", type: "textarea", ph: "没有就留空，会基于论文本身生成…" },
    ],
    4: [
      { key: "app", label: "要运营的 App 名称", type: "text", ph: "例如：叠叠社", required: true },
      { key: "competitors", label: "对比竞品（多个用空格分隔；留空=种草计划）", type: "text", ph: "例如：星野 筑梦岛 猫箱" },
    ],
  };

  intentGrid.addEventListener("click", (e) => {
    const el = e.target.closest(".intent");
    if (!el) return;
    document.querySelectorAll(".intent").forEach((n) => n.classList.remove("selected"));
    el.classList.add("selected");
    currentIntent = el.dataset.intent;
    renderForm(currentIntent);
    formCard.hidden = false;
    configCard.hidden = false;
    generateBtn.hidden = false;
    resultCard.hidden = true;
  });

  function renderForm(intent) {
    formFields.innerHTML = "";
    INTENT_FIELDS[intent].forEach((f) => {
      const label = document.createElement("label");
      label.className = "field-label";
      label.textContent = f.label + (f.required ? " *" : "");
      formFields.appendChild(label);

      let input;
      if (f.type === "textarea") {
        input = document.createElement("textarea");
      } else {
        input = document.createElement("input");
        input.type = "text";
      }
      input.id = "f_" + f.key;
      input.placeholder = f.ph || "";
      input.dataset.key = f.key;
      input.dataset.required = f.required ? "1" : "0";
      formFields.appendChild(input);
    });
  }

  // ---------------- 长度联动 ----------------
  const lengthSelect = document.getElementById("lengthSelect");
  const customLength = document.getElementById("customLength");
  lengthSelect.addEventListener("change", () => {
    customLength.hidden = lengthSelect.value !== "自定义";
  });

  function resolveLengthDesc() {
    const v = lengthSelect.value;
    if (v === "短") return "约50字（短）";
    if (v === "中") return "约200字（中）";
    if (v === "长") return "约500字（长），最多不超过2000字";
    const c = customLength.value.trim();
    return c ? `${c}（自定义字数范围）` : "约200字（中）";
  }

  // ---------------- 生成 ----------------
  generateBtn.addEventListener("click", async () => {
    const apiKey = document.getElementById("apiKey").value.trim();
    const searchKey = document.getElementById("searchKey").value.trim();
    if (!apiKey) {
      showStatus("请先在上方填写 DeepSeek API Key。", true);
      return;
    }
    if (!currentIntent) {
      showStatus("请先选择目标（意图）。", true);
      return;
    }

    // 收集表单数据
    const data = {};
    let missing = false;
    document.querySelectorAll("#formFields [data-key]").forEach((el) => {
      const v = el.value.trim();
      if (el.dataset.required === "1" && !v) {
        missing = true;
        el.style.borderColor = "#ff6b6b";
      } else {
        el.style.borderColor = "";
      }
      data[el.dataset.key] = el.value;
    });
    if (missing) {
      showStatus("还有必填项没填（标红的输入框）。", true);
      return;
    }

    // 意图1：资讯内容与搜索 Key 至少填一个
    if (currentIntent === "1" && !(data.content || "").trim() && !searchKey) {
      showStatus("意图1：请粘贴资讯内容，或在上方填写 Tavily 搜索 Key 以联网获取。", true);
      const c = document.getElementById("f_content");
      if (c) c.style.borderColor = "#ff6b6b";
      return;
    }

    const platforms = document.getElementById("platforms").value
      .split(/\s+/).filter(Boolean);
    const lengthDesc = resolveLengthDesc();

    generateBtn.disabled = true;
    showStatus("正在生成（流式输出）…");
    showLivePreview();

    const payload = {
      api_key: apiKey,
      intent: currentIntent,
      data: data,
      platforms: platforms,
      length_desc: lengthDesc,
      search_key: searchKey,
    };

    try {
      const fullText = await generateStream(payload);
      const result = extractJson(fullText);
      renderResult(platforms, result);
      hideStatus();
    } catch (err) {
      showStatus("生成失败：" + err.message, true);
    } finally {
      generateBtn.disabled = false;
    }
  });

  // ---------------- 流式输出（SSE） ----------------
  function showLivePreview() {
    resultCard.hidden = false;
    resultEl.innerHTML = "";
    const block = document.createElement("div");
    block.className = "platform-block";
    const h = document.createElement("h3");
    h.textContent = "正在生成…";
    const content = document.createElement("div");
    content.className = "copy-content";
    content.id = "livePreview";
    content.style.color = "#b9b3d6";
    content.style.fontFamily = "monospace";
    content.style.fontSize = "13px";
    block.appendChild(h);
    block.appendChild(content);
    resultEl.appendChild(block);
    resultCard.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function updateLivePreview(text) {
    const el = document.getElementById("livePreview");
    if (el) el.textContent = text;
  }

  async function generateStream(payload) {
    const resp = await fetch("/api/generate/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resp.ok) {
      let detail = `请求失败（${resp.status}）`;
      try { detail = (await resp.json()).detail || detail; } catch (_) {}
      throw new Error(detail);
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let fullText = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop();
      for (const part of parts) {
        const trimmed = part.trim();
        if (!trimmed.startsWith("data:")) continue;
        const dataStr = trimmed.slice(5).trim();
        if (dataStr === "[DONE]") continue;
        let obj;
        try { obj = JSON.parse(dataStr); } catch (_) { continue; }
        if (obj.error) throw new Error(obj.error);
        if (obj.delta) {
          fullText += obj.delta;
          updateLivePreview(fullText);
        }
      }
    }
    return fullText;
  }

  function extractJson(text) {
    let cleaned = (text || "").trim();
    const m = cleaned.match(/```(?:json)?\s*([\s\S]*?)\s*```/);
    if (m) cleaned = m[1].trim();
    try { return JSON.parse(cleaned); } catch (_) {}
    const s = cleaned.indexOf("{");
    const e = cleaned.lastIndexOf("}");
    if (s !== -1 && e > s) {
      try { return JSON.parse(cleaned.slice(s, e + 1)); } catch (_) {}
    }
    throw new Error("无法解析模型返回的结果");
  }

  let currentResult = null;
  let currentPlatforms = [];

  function renderResult(platforms, result) {
    currentResult = result;
    currentPlatforms = platforms;
    resultEl.innerHTML = "";
    platforms.forEach((p) => {
      const block = document.createElement("div");
      block.className = "platform-block";
      const h = document.createElement("h3");
      h.textContent = p;
      const btn = document.createElement("button");
      btn.className = "copy-btn";
      btn.textContent = "复制";
      const content = document.createElement("div");
      content.className = "copy-content";
      content.textContent = result[p] || "（未生成）";
      btn.addEventListener("click", () => copyText(result[p] || "", btn));
      h.appendChild(btn);
      block.appendChild(h);
      block.appendChild(content);
      resultEl.appendChild(block);
    });

    if (result["引流标签"]) {
      resultEl.appendChild(metaBlock("推荐引流标签", result["引流标签"]));
    }
    if (result["图文提示词"]) {
      resultEl.appendChild(metaBlock("推荐图文提示词", result["图文提示词"]));
    }

    resultEl.appendChild(refineBlock());

    resultCard.hidden = false;
    resultCard.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function refineBlock() {
    const block = document.createElement("div");
    block.className = "meta-block";
    block.style.borderColor = "rgba(120,115,245,0.5)";
    const h = document.createElement("h3");
    h.textContent = "基于这个继续改";
    h.style.color = "#a18cd1";
    const input = document.createElement("input");
    input.type = "text";
    input.id = "refineInput";
    input.placeholder = "输入修改意见，如：语气再活泼点 / 改成第一人称 / 标题加个钩子";
    const btn = document.createElement("button");
    btn.className = "copy-btn";
    btn.textContent = "继续修改";
    btn.style.marginTop = "10px";
    btn.style.width = "100%";
    btn.style.padding = "12px";
    btn.addEventListener("click", () => doRefine(input.value.trim()));
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") doRefine(input.value.trim()); });
    block.appendChild(h);
    block.appendChild(input);
    block.appendChild(btn);
    return block;
  }

  async function doRefine(feedback) {
    if (!feedback) {
      showStatus("请先输入修改意见。", true);
      return;
    }
    if (!currentResult) {
      showStatus("没有可修改的结果。", true);
      return;
    }
    const apiKey = document.getElementById("apiKey").value.trim();
    generateBtn.disabled = true;
    showStatus("正在按修改意见重新生成…");
    showLivePreview();
    try {
      const resp = await fetch("/api/generate/refine", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          api_key: apiKey,
          previous_result: JSON.stringify(currentResult),
          feedback: feedback,
          platforms: currentPlatforms,
          length_desc: resolveLengthDesc(),
        }),
      });
      const json = await resp.json();
      if (!resp.ok) throw new Error(json.detail || `请求失败（${resp.status}）`);
      renderResult(json.platforms || currentPlatforms, json.result || {});
      hideStatus();
    } catch (err) {
      showStatus("修改失败：" + err.message, true);
    } finally {
      generateBtn.disabled = false;
    }
  }

  function metaBlock(title, text) {
    const block = document.createElement("div");
    block.className = "meta-block";
    const h = document.createElement("h3");
    h.textContent = title;
    const btn = document.createElement("button");
    btn.className = "copy-btn";
    btn.textContent = "复制";
    btn.addEventListener("click", () => copyText(text, btn));
    h.appendChild(btn);
    const content = document.createElement("div");
    content.className = "copy-content";
    content.textContent = text;
    block.appendChild(h);
    block.appendChild(content);
    return block;
  }

  function copyText(text, btn) {
    navigator.clipboard.writeText(text).then(() => {
      const old = btn.textContent;
      btn.textContent = "已复制";
      setTimeout(() => (btn.textContent = old), 1200);
    }).catch(() => {
      btn.textContent = "复制失败";
      setTimeout(() => (btn.textContent = "复制"), 1200);
    });
  }

  function showStatus(msg, isError) {
    statusEl.hidden = false;
    statusEl.textContent = msg;
    statusEl.classList.toggle("error", !!isError);
  }
  function hideStatus() {
    statusEl.hidden = true;
  }

  // ---------------- 知识库（RAG） ----------------
  const ragUploadBtn = document.getElementById("ragUploadBtn");
  const ragClearBtn = document.getElementById("ragClearBtn");
  const ragText = document.getElementById("ragText");
  const ragStatus = document.getElementById("ragStatus");

  function setRagStatus(msg, isError) {
    ragStatus.textContent = msg;
    ragStatus.classList.toggle("error", !!isError);
  }

  ragUploadBtn.addEventListener("click", async () => {
    const apiKey = document.getElementById("apiKey").value.trim();
    const text = ragText.value.trim();
    if (!apiKey) { setRagStatus("请先填写 API Key。", true); return; }
    if (!text) { setRagStatus("请先粘贴知识库内容。", true); return; }
    ragUploadBtn.disabled = true;
    setRagStatus("正在向量化上传…");
    try {
      const resp = await fetch("/api/rag/upload", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ api_key: apiKey, text: text }),
      });
      const json = await resp.json();
      if (!resp.ok) throw new Error(json.detail || `上传失败（${resp.status}）`);
      setRagStatus(`已上传，切分为 ${json.chunks} 个片段`);
    } catch (err) {
      setRagStatus("上传失败：" + err.message, true);
    } finally {
      ragUploadBtn.disabled = false;
    }
  });

  ragClearBtn.addEventListener("click", async () => {
    try {
      await fetch("/api/rag/clear", { method: "POST" });
      setRagStatus("已清空知识库");
    } catch (_) { setRagStatus("清空失败", true); }
  });

  (async () => {
    try {
      const r = await fetch("/api/rag/status");
      const j = await r.json();
      if (j.count > 0) setRagStatus(`知识库已有 ${j.count} 个片段`);
    } catch (_) {}
  })();
})();
