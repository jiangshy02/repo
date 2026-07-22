"""Token Platform Log Analyzer — Sub-skill: Latency Analyzer
分析模型服务时延 P50/P90 及高压时段
"""

import statistics
from collections import defaultdict
from datetime import datetime
from typing import Any


def analyze(sessions: list[dict]) -> dict[str, Any]:
    """
    Module 1: Model Service Quality — latency P50/P90/P99 per model.
    Returns dict conforming to skill_definition.yaml latency_analyzer output schema.
    """
    latency_by_model = defaultdict(list)
    model_sessions = defaultdict(int)
    hourly_latency = defaultdict(lambda: defaultdict(list))

    for s in sessions:
        model = s['model_name']
        model_sessions[model] += 1
        created = datetime.fromisoformat(s['times']['created_time'])
        ended = datetime.fromisoformat(s['times']['end_time'])
        latency_sec = (ended - created).total_seconds()
        latency_ms = latency_sec * 1000
        latency_by_model[model].append(latency_ms)
        hour_key = f"{created.date()}T{created.hour:02d}"
        hourly_latency[model][hour_key].append(latency_ms)

    metrics = {}
    high_pressure_models = []
    sla_violations = []
    SLA_THRESHOLD_P90_MS = 120_000  # 120s P90 threshold

    for model in sorted(latency_by_model.keys()):
        lats = sorted(latency_by_model[model])
        n = len(lats)
        if n == 0:
            continue

        p50 = lats[n // 2]
        p90 = lats[int(n * 0.90)]
        p95 = lats[int(n * 0.95)]
        p99 = lats[int(n * 0.99)]
        avg = statistics.mean(lats)
        tail_ratio = p90 / p50 if p50 > 0 else 0

        is_tail_heavy = tail_ratio > 3.0
        is_high_pressure = p99 > 300_000 or p90 > SLA_THRESHOLD_P90_MS

        metrics[model] = {
            "sessions": model_sessions[model],
            "avg_latency_ms": round(avg, 1),
            "p50_ms": round(p50, 1),
            "p90_ms": round(p90, 1),
            "p95_ms": round(p95, 1),
            "p99_ms": round(p99, 1),
            "max_ms": round(max(lats), 1),
            "tail_ratio_p90_p50": round(tail_ratio, 2),
            "tail_heavy": is_tail_heavy,
        }

        if is_high_pressure:
            # Find consecutive high-pressure hour windows
            sorted_hours = sorted(hourly_latency[model].keys())
            violations = []
            for hk in sorted_hours:
                h_lats = sorted(hourly_latency[model][hk])
                if h_lats:
                    h_p90 = h_lats[int(len(h_lats) * 0.90)]
                    if h_p90 > SLA_THRESHOLD_P90_MS:
                        violations.append({"hour": hk, "p90_ms": round(h_p90, 1)})

            high_pressure_models.append({
                "model_id": model,
                "p50_ms": metrics[model]["p50_ms"],
                "p90_ms": metrics[model]["p90_ms"],
                "p99_ms": metrics[model]["p99_ms"],
                "tail_heavy": is_tail_heavy,
                "sessions": model_sessions[model],
            })

            # Build SLA violation intervals (consecutive hours)
            if len(violations) >= 3:
                # Group consecutive violations
                groups = []
                current = [violations[0]]
                for v in violations[1:]:
                    prev_hour = int(current[-1]["hour"].split("T")[1])
                    curr_hour = int(v["hour"].split("T")[1])
                    if curr_hour == prev_hour + 1 or (prev_hour == 23 and curr_hour == 0):
                        current.append(v)
                    else:
                        if len(current) >= 3:
                            groups.append(current)
                        current = [v]
                if len(current) >= 3:
                    groups.append(current)
                for g in groups:
                    sla_violations.append({
                        "model_id": model,
                        "start_hour": g[0]["hour"],
                        "end_hour": g[-1]["hour"],
                        "consecutive_hours": len(g),
                        "max_p90_ms": max(v["p90_ms"] for v in g),
                        "avg_p90_ms": round(statistics.mean(v["p90_ms"] for v in g), 1),
                    })

    # Root cause & scaling recommendations
    root_cause = ""
    scaling_rec = ""
    if high_pressure_models:
        most_stressed = max(high_pressure_models, key=lambda x: x["p99_ms"])
        root_cause = (
            f"模型 {most_stressed['model_id']} 的 P99 时延达 {most_stressed['p99_ms']}ms，"
            f"远高于 P50 的 {most_stressed['p50_ms']}ms，存在严重长尾延迟。"
            f"结合会话数 {most_stressed['sessions']}，判断为高负载叠加部分请求被 stick 导致的性能退化。"
        )
        scaling_rec = (
            f"建议优先为 {most_stressed['model_id']} 增加部署实例，"
            f"并配置请求超时熔断机制（建议阈值 < {int(most_stressed['p99_ms']) * 3}ms）。"
        )

    return {
        "high_pressure_models": high_pressure_models,
        "sla_violations": sla_violations,
        "root_cause_hypothesis": root_cause,
        "scaling_recommendation": scaling_rec,
        "metrics": metrics,
    }