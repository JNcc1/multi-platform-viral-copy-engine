# -*- coding: utf-8 -*-
"""
生成质量评测脚本（eval）
用法：
    python eval.py result.json
对多平台文案生成结果做规则化质量打分，输出每个平台的得分与问题。
满分 5 分，维度：长度 / AI 味 / 实质内容 / 口语色彩 / 排比堆砌。
"""

import json
import re
import sys

# AI 味高频词（命中的越少越好）
AI_FLAVOR_WORDS = [
    "首先", "其次", "再次", "最后", "总而言之", "综上所述",
    "值得注意的是", "不难发现", "由此可见", "不仅", "让我们一起",
    "是不是很", "简直了",
]

MIN_LEN = 50
MAX_LEN = 2000


def load_result(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def score_text(text: str) -> tuple:
    """返回 (得分, 问题列表)。满分 5。"""
    score = 0
    issues = []
    text = (text or "").strip()
    n = len(text)

    # 1. 长度合理
    if MIN_LEN <= n <= MAX_LEN:
        score += 1
    else:
        issues.append(f"长度 {n} 不在合理区间 [{MIN_LEN}, {MAX_LEN}]")

    # 2. AI 味词少
    hits = [w for w in AI_FLAVOR_WORDS if w in text]
    if len(hits) <= 1:
        score += 1
    else:
        issues.append(f"AI味词偏多: {hits}")

    # 3. 有实质内容（非纯符号/标签堆砌）
    visible = len(re.sub(r"[#\s]", "", text))
    if visible >= 30:
        score += 1
    else:
        issues.append("实质内容偏少")

    # 4. 有口语/个人色彩
    personal = ["我", "你", "感觉", "其实", "真的", "挺", "吧", "啊", "呢"]
    if any(w in text for w in personal):
        score += 1
    else:
        issues.append("缺少口语/个人色彩")

    # 5. 无明显模板化排比（连续三段结构相似的短句）
    if not re.search(r"([^。！？\n]{2,10}[。！？]){3,}", text):
        score += 1
    else:
        issues.append("疑似排比堆砌")

    return score, issues


def main():
    if len(sys.argv) < 2:
        print("用法：python eval.py <结果json文件>")
        sys.exit(1)

    result = load_result(sys.argv[1])

    total = 0
    count = 0
    print("=" * 60)
    print("生成质量评测报告")
    print("=" * 60)
    for key, val in result.items():
        if key in ("引流标签", "图文提示词"):
            continue
        if isinstance(val, str) and val.strip():
            s, issues = score_text(val)
            total += s
            count += 1
            print(f"\n【{key}】得分 {s}/5")
            for iss in issues:
                print(f"  - {iss}")

    if count:
        print("\n" + "=" * 60)
        print(f"平均得分：{total / count:.1f}/5（共 {count} 个平台）")
        print("=" * 60)
    else:
        print("未找到可评测的文案内容")


if __name__ == "__main__":
    main()
