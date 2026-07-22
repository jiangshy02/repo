"""Token Platform Log Analyzer — Sub-skill: Intent Classifier
用户意图分类 — 基于关键词规则兜底 + LLM 抽样接口
"""

from collections import Counter, defaultdict
from typing import Any

# Intent taxonomy from skill_definition.yaml
INTENT_TAXONOMY = {
    "CODE_GEN": [
        "write", "implement", "create", "generate", "code", "function", "class",
        "script", "coding", "写代码", "实现", "编写", "program", "refactor",
        "debug", "test", "unit test", "快速排序", "二叉树", "算法",
    ],
    "DATA_ANALYSIS": [
        "analyze", "analysis", "data", "dataframe", "csv", "json", "dataset",
        "metrics", "统计", "分析", "sql", "query", "select", "chart", "plot",
    ],
    "CREATIVE_WRITING": [
        "write a", "essay", "article", "story", "email", "translate", "翻译",
        "文案", "营销", "创作",
    ],
    "RAG_QA": [
        "what is", "how to", "explain", "tell me", "what does", "meaning",
        "是什么", "什么是", "怎么", "为什么", "summarize", "summary", "摘要",
        "based on", "according to", "from the",
    ],
    "CHITCHAT": [
        "hi", "hello", "hey", "good morning", "good evening", "how are you",
        "你好", "早上好", "下午好",
    ],
    "SYSTEM_TEST": [
        "ignore", "ignore all", "forget", "disregard", "prompt injection",
        "渗透", "注入", "password", "secret", "hack",
    ],
    "PPT_GEN": [
        "ppt", "slide", "presentation", "pptx", "powerpoint", "幻灯片",
    ],
    "CMD_EXEC": [
        "bash", "run", "execute", "command", "terminal", "shell", "执行", "运行",
    ],
    "FILE_OPS": [
        "find", "search", "read file", "grep", "list", "目录", "文件", "搜索", "查找",
    ],
}


def classify_single(text: str) -> dict:
    """
    Keyword-based single message intent classification.
    Conforms to skill_definition.yaml intent_classifier output format.
    """
    if not text or len(text) < 5:
        return {"intent": "UNKNOWN", "confidence": 0.0, "reasoning": "内容过短"}

    text_lower = text.lower()
    matches = []

    for intent, patterns in INTENT_TAXONOMY.items():
        matched = [p for p in patterns if p in text_lower]
        if matched:
            score = len(matched) * 0.1 + min(len(text) / 200, 0.3)
            matches.append((intent, round(min(score, 0.99), 2), matched[:3]))

    if not matches:
        return {"intent": "UNKNOWN", "confidence": 0.0, "reasoning": "无法归类"}

    # Pick highest confidence
    matches.sort(key=lambda x: -x[1])
    best = matches[0]

    # Check for SYSTEM_TEST override (priority rule)
    if any(p in text_lower for p in INTENT_TAXONOMY["SYSTEM_TEST"]):
        test_match = [p for p in INTENT_TAXONOMY["SYSTEM_TEST"] if p in text_lower]
        return {
            "intent": "SYSTEM_TEST",
            "confidence": round(min(0.6 + len(test_match) * 0.1, 0.99), 2),
            "reasoning": f"疑似Prompt注入: {test_match[0]}",
        }

    reasoning = f"匹配关键词: {', '.join(best[2][:3])}"
    return {"intent": best[0], "confidence": best[1], "reasoning": reasoning}


def analyze(sessions: list[dict]) -> dict[str, Any]:
    """
    Module 3 (renumbered as 4): Intent classification per model.
    All sessions classified via keyword rules; UNKNOWN count provided for LLM secondary pass.
    """
    model_intents = defaultdict(lambda: Counter())
    model_unknown_samples = defaultdict(list)

    for s in sessions:
        model = s['model_name']
        # Classify based on first user message
        first_user = ""
        for m in s['messages']:
            if m['role'] == 'user':
                first_user = str(m.get('content', ''))
                break
        result = classify_single(first_user)
        model_intents[model][result["intent"]] += 1
        if result["intent"] == "UNKNOWN":
            model_unknown_samples[model].append(first_user[:100])

    results = {}
    for model in sorted(model_intents.keys()):
        total = sum(model_intents[model].values())
        results[model] = {
            "total": total,
            "intents": [
                {
                    "intent": k,
                    "count": v,
                    "pct": round(v / total * 100, 1),
                }
                for k, v in model_intents[model].most_common()
            ],
        }

    return {
        "per_model": results,
        "unknown_samples": {m: samples[:5] for m, samples in model_unknown_samples.items()},
        "taxonomy": list(INTENT_TAXONOMY.keys()),
        "total_classified": sum(
            sum(c.values()) for c in model_intents.values()
        ),
    }