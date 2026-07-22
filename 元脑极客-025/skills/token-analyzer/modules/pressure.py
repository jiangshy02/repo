"""Token Platform Log Analyzer — Sub-skill: Traffic Pattern / Hourly Pressure
时段压力分布分析
"""

from collections import Counter, defaultdict
from datetime import datetime
from typing import Any


def analyze(sessions: list[dict]) -> dict[str, Any]:
    """
    Module 3: Hourly pressure distribution per model.
    Identifies peak/valley hours and suggests elastic scheduling.
    """
    hourly = defaultdict(lambda: Counter())
    hourly_all = Counter()

    for s in sessions:
        created = datetime.fromisoformat(s['times']['created_time'])
        hour = created.hour
        hourly[s['model_name']][hour] += 1
        hourly_all[hour] += 1

    results = {}
    for model in sorted(hourly.keys()):
        hours = hourly[model]
        if not hours:
            continue
        peak_hour = max(hours, key=hours.get)
        valley_hour = min(hours, key=hours.get)
        peak_val = hours[peak_hour]
        valley_val = hours[valley_hour]
        ratio = round(peak_val / valley_val, 1) if valley_val else float('inf')

        # Identify business hours (8:00-18:00 vs night)
        biz_hours_sum = sum(hours[h] for h in range(8, 19))
        night_hours_sum = sum(hours[h] for h in list(range(0, 8)) + list(range(19, 24)))
        biz_ratio = round(biz_hours_sum / night_hours_sum, 1) if night_hours_sum else float('inf')

        results[model] = {
            "peak_hour": peak_hour,
            "peak_count": peak_val,
            "valley_hour": valley_hour,
            "valley_count": valley_val,
            "peak_valley_ratio": ratio,
            "business_day_hourly_ratio": biz_ratio,
            "business_day_total": biz_hours_sum,
            "night_total": night_hours_sum,
            "hourly_distribution": {str(h): hours[h] for h in sorted(hours.keys())},
        }

    # Combined hourly totals
    combined_distribution = {str(h): hourly_all[h] for h in sorted(hourly_all.keys())}

    # Overall peak/valley
    combined_peak_hour = max(hourly_all, key=hourly_all.get)
    combined_valley_hour = min(hourly_all, key=hourly_all.get)

    return {
        "per_model": results,
        "combined_hourly": combined_distribution,
        "overall_peak_hour": combined_peak_hour,
        "overall_peak_count": hourly_all[combined_peak_hour],
        "overall_valley_hour": combined_valley_hour,
        "overall_valley_count": hourly_all[combined_valley_hour],
        "overall_peak_valley_ratio": round(
            hourly_all[combined_peak_hour] / hourly_all[combined_valley_hour], 1
        ) if hourly_all[combined_valley_hour] else float('inf'),
    }