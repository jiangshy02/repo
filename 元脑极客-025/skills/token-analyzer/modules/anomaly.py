"""Token Platform Log Analyzer — Sub-skill: Anomaly Detector
异常请求识别 — 三维交叉验证（频率 + 语义 + 行为）
"""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Any
import statistics

CLIENT_PATTERNS = [
    ('OpenClaw', ['OpenClaw']),
    ('ClaudeCode', ['Claude Code', 'Claude Agent', 'Claude Agent SDK']),
    ('OpenCode', ['OpenCode', 'opencode']),
    ('Hermes', ['Hermes']),
    ('OpenClaw-internal', ['summarizer', 'session summary', 'structured summary', 'merge summaries']),
    ('CodeBuddy', ['CodeBuddy']),
    ('CustomAgent', ['无限流游戏']),
]


def identify_client(session: dict) -> str:
    for m in session['messages']:
        if m['role'] == 'system':
            c = str(m.get('content', ''))
            for name, patterns in CLIENT_PATTERNS:
                for p in patterns:
                    if p in c:
                        return name
            break
    return 'Other'


def _jaccard_similarity(a: str, b: str) -> float:
    """Token-level Jaccard similarity between two strings."""
    set_a = set(a.lower().split())
    set_b = set(b.lower().split())
    if not set_a and not set_b:
        return 1.0
    intersection = set_a & set_b
    union = set_a | set_b
    return len(intersection) / len(union)


def _z_score(value: float, mean: float, std: float) -> float:
    if std == 0:
        return 0.0
    return (value - mean) / std


def analyze(sessions: list[dict]) -> dict[str, Any]:
    """
    Module 6: Anomaly detection with 3D cross-validation.
    Conforms to skill_definition.yaml anomaly_detector output schema.
    """
    # Build per-client time sequences and content sequences
    client_times = defaultdict(list)
    client_contents = defaultdict(list)  # first user message content per session
    client_session_map = defaultdict(list)

    for s in sessions:
        client = identify_client(s)
        created = datetime.fromisoformat(s['times']['created_time'])
        client_times[client].append(created)

        first_user = ""
        for m in s['messages']:
            if m['role'] == 'user':
                first_user = str(m.get('content', ''))
                break
        client_contents[client].append(first_user)
        client_session_map[client].append(s['conversation_id'])

    all_anomalies = []

    for client in sorted(client_times.keys()):
        times = client_times[client]
        contents = client_contents[client]
        if len(times) < 10:
            continue

        times_sorted = sorted(times)
        total_seconds = (times_sorted[-1] - times_sorted[0]).total_seconds()
        overall_qps = len(times) / total_seconds * 60 if total_seconds > 0 else 0

        # === DIMENSION 1: Frequency Analysis ===
        # Sliding window burst detection
        freq_score = 0
        freq_detail = ""
        intervals = []
        for j in range(1, len(times_sorted)):
            intervals.append((times_sorted[j] - times_sorted[j-1]).total_seconds())

        # Check for mechanical regularity (distillation pattern)
        if intervals:
            interval_mean = statistics.mean(intervals)
            interval_std = statistics.stdev(intervals) if len(intervals) > 1 else 0
            cv = interval_std / interval_mean if interval_mean > 0 else 0  # coefficient of variation
            if cv < 0.3 and interval_mean < 60:  # very regular short intervals
                freq_score = 0.8
                freq_detail = f"请求间隔机械式规律 (CV={cv:.2f}, avg_interval={interval_mean:.0f}s)"
            else:
                # Count burst windows
                burst_count = 0
                for j in range(len(times_sorted) - 4):
                    if (times_sorted[j+4] - times_sorted[j]).total_seconds() <= 60:
                        burst_count += 1
                if burst_count > len(times_sorted) * 0.05:  # >5% of sessions are bursts
                    freq_score = 0.6
                    freq_detail = f"高频burst窗口: {burst_count}次 (总会话{len(times)}的{round(burst_count/len(times)*100,1)}%)"
                elif burst_count > 0:
                    freq_score = 0.3
                    freq_detail = f"少量burst: {burst_count}次"

        # === DIMENSION 2: Semantic Similarity ===
        sem_score = 0
        sem_detail = ""
        if len(contents) >= 5:
            # Compare consecutive contents for high similarity
            high_sim_pairs = 0
            for j in range(1, min(len(contents), 50)):
                sim = _jaccard_similarity(contents[j-1], contents[j])
                if sim > 0.7:
                    high_sim_pairs += 1
            sim_rate = high_sim_pairs / min(len(contents), 50)
            if sim_rate > 0.5:
                sem_score = 0.8
                sem_detail = f"内容高度同质 (相邻请求Jaccard>0.7比例: {round(sim_rate*100, 1)}%)"
            elif sim_rate > 0.2:
                sem_score = 0.4
                sem_detail = f"中等内容同质 (相邻请求Jaccard>0.7比例: {round(sim_rate*100, 1)}%)"

        # === DIMENSION 3: Behavioral Analysis ===
        beh_score = 0
        beh_detail = ""
        # Check for traversal patterns (systematic keyword scanning)
        traversal_indicators = 0
        for c in contents[:30]:
            text_lower = c.lower()
            if any(kw in text_lower for kw in ["what is", "define", "explain", "什么是", "define", "list"]):
                traversal_indicators += 1
        if traversal_indicators > 10 and overall_qps > 1:
            beh_score = 0.7
            beh_detail = f"遍历式查询模式: {traversal_indicators}次定义/列举类请求"
        elif overall_qps > 5:
            beh_score = 0.5
            beh_detail = f"QPS高 ({round(overall_qps, 1)} reqs/min)"

        # === 3D Cross-Validation ===
        verdict = "normal"
        risk_level = "low"
        recommended_action = "none"

        high_dims = sum(1 for s in [freq_score, sem_score, beh_score] if s >= 0.7)
        med_dims = sum(1 for s in [freq_score, sem_score, beh_score] if 0.3 <= s < 0.7)

        if high_dims >= 2:
            verdict = "confirmed_abuse"
            risk_level = "high"
            recommended_action = "rate_limit"
        elif high_dims == 1 or med_dims >= 2:
            verdict = "suspected_abuse"
            risk_level = "medium" if high_dims == 1 else "medium"
            recommended_action = "manual_review"
        elif med_dims == 1:
            verdict = "normal"
            risk_level = "low"
            recommended_action = "none"

        sample_evidence = [
            {"session_id": client_session_map[client][0][:20] + "...", "content_preview": contents[0][:80]}
        ] if contents else []

        if verdict != "normal":
            all_anomalies.append({
                "client": client,
                "verdict": verdict,
                "risk_level": risk_level,
                "evidence_summary": f"{freq_detail}; {sem_detail}; {beh_detail}" if freq_detail or sem_detail or beh_detail else "常规请求",
                "dimension_scores": {
                    "frequency": {"score": round(freq_score, 2), "detail": freq_detail},
                    "semantic": {"score": round(sem_score, 2), "detail": sem_detail},
                    "behavior": {"score": round(beh_score, 2), "detail": beh_detail},
                },
                "recommended_action": recommended_action,
                "sample_evidence": sample_evidence,
                "total_sessions_analyzed": len(times),
            })

    # Sort by risk level
    risk_order = {"high": 0, "medium": 1, "low": 2}
    all_anomalies.sort(key=lambda x: risk_order.get(x["risk_level"], 3))

    confirmed = [a for a in all_anomalies if a["verdict"] == "confirmed_abuse"]
    suspected = [a for a in all_anomalies if a["verdict"] == "suspected_abuse"]

    return {
        "anomalies": all_anomalies,
        "confirmed_abuse_count": len(confirmed),
        "suspected_abuse_count": len(suspected),
        "total_analyzed_clients": len(client_times),
        "burst_detection_summary": {
            "confirmed": [a["client"] for a in confirmed],
            "suspected": [a["client"] for a in suspected],
        },
    }