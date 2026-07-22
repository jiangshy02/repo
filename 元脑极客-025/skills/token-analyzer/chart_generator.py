"""Token Platform Log Analyzer — Chart Generator
Generates matplotlib visualization charts for the report.
"""

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import os
import json
from typing import Any

# Configure Chinese font if available
try:
    plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
except Exception:
    pass


def generate_all(metrics: dict, output_dir: str) -> list[str]:
    """Generate all charts and return list of saved file paths."""
    os.makedirs(os.path.join(output_dir, 'charts'), exist_ok=True)
    charts = []

    charts.append(_chart_latency_comparison(metrics, output_dir))
    charts.append(_chart_hourly_heatmap(metrics, output_dir))
    charts.append(_chart_intent_distribution(metrics, output_dir))
    charts.append(_chart_source_distribution(metrics, output_dir))
    charts.append(_chart_conversation_length(metrics, output_dir))
    charts.append(_chart_anomaly_summary(metrics, output_dir))

    return [c for c in charts if c]


def _chart_latency_comparison(metrics: dict, output_dir: str) -> str:
    """Chart 1: P50/P90/P99 bar comparison across models."""
    quality = metrics.get('service_quality', {}).get('metrics', {})
    if not quality:
        return ''

    models = list(quality.keys())
    p50 = [quality[m]['p50_ms'] / 1000 for m in models]
    p90 = [quality[m]['p90_ms'] / 1000 for m in models]
    p99 = [quality[m]['p99_ms'] / 1000 for m in models]

    fig, ax = plt.subplots(figsize=(10, 5))
    x = range(len(models))
    width = 0.25
    ax.bar([i - width for i in x], p50, width, label='P50', color='#4CAF50')
    ax.bar(x, p90, width, label='P90', color='#FF9800')
    ax.bar([i + width for i in x], p99, width, label='P99', color='#F44336')
    ax.set_xlabel('Model')
    ax.set_ylabel('Latency (s)')
    ax.set_title('Model Latency Comparison (P50 / P90 / P99)')
    ax.set_xticks(x)
    ax.set_xticklabels([m.split('-')[0] for m in models], rotation=15)
    ax.legend()
    ax.set_yscale('log')
    ax.yaxis.set_major_formatter(ticker.FormatStrFormatter('%.0f'))
    plt.tight_layout()
    path = os.path.join(output_dir, 'charts', 'latency_comparison.png')
    plt.savefig(path, dpi=150)
    plt.close()
    return path


def _chart_hourly_heatmap(metrics: dict, output_dir: str) -> str:
    """Chart 2: Combined hourly request distribution."""
    hourly = metrics.get('hourly_pressure', {})
    combined = hourly.get('combined_hourly', {})
    if not combined:
        return ''

    hours = sorted(int(h) for h in combined.keys())
    counts = [combined[str(h)] for h in hours]

    fig, ax = plt.subplots(figsize=(12, 4))
    colors = ['#2196F3' if 8 <= h <= 18 else '#BBDEFB' for h in hours]
    ax.bar(hours, counts, color=colors, edgecolor='white', linewidth=0.5)
    ax.set_xlabel('Hour')
    ax.set_ylabel('Request Count')
    ax.set_title('24h Request Distribution (Blue = Business Hours)')
    ax.set_xticks(range(0, 24))
    ax.axvspan(8, 19, alpha=0.05, color='blue', label='Business Hours (8:00-18:00)')
    ax.legend()
    plt.tight_layout()
    path = os.path.join(output_dir, 'charts', 'hourly_distribution.png')
    plt.savefig(path, dpi=150)
    plt.close()
    return path


def _chart_intent_distribution(metrics: dict, output_dir: str) -> str:
    """Chart 3: Intent distribution per model (grouped bar)."""
    intent_data = metrics.get('intent_classification', {}).get('per_model', {})
    if not intent_data:
        return ''

    # Get top 5 intents overall
    all_intents = {}
    for model_data in intent_data.values():
        for item in model_data.get('intents', []):
            all_intents[item['intent']] = all_intents.get(item['intent'], 0) + item['count']
    top_intents = sorted(all_intents, key=all_intents.get, reverse=True)[:6]
    if 'UNKNOWN' in top_intents:
        top_intents.remove('UNKNOWN')

    models = list(intent_data.keys())
    fig, ax = plt.subplots(figsize=(12, 5))
    x = range(len(models))
    width = 0.12
    colors = plt.cm.tab10(range(len(top_intents)))

    for idx, intent in enumerate(top_intents):
        vals = []
        for model in models:
            found = [i['pct'] for i in intent_data[model].get('intents', []) if i['intent'] == intent]
            vals.append(found[0] if found else 0)
        offset = (idx - len(top_intents) / 2 + 0.5) * width
        ax.bar([i + offset for i in x], vals, width, label=intent, color=colors[idx])

    ax.set_xlabel('Model')
    ax.set_ylabel('Percentage (%)')
    ax.set_title('Intent Distribution by Model')
    ax.set_xticks(x)
    ax.set_xticklabels([m.split('-')[0] for m in models], rotation=15)
    ax.legend(loc='upper right', fontsize=8)
    plt.tight_layout()
    path = os.path.join(output_dir, 'charts', 'intent_distribution.png')
    plt.savefig(path, dpi=150)
    plt.close()
    return path


def _chart_source_distribution(metrics: dict, output_dir: str) -> str:
    """Chart 4: Source distribution pie chart."""
    sources = metrics.get('source_distribution', {})
    sd = sources.get('source_distribution', {})
    if not sd:
        return ''

    labels = list(sd.keys())
    sizes = [sd[k]['sessions'] for k in labels]
    colors = plt.cm.Set3(range(len(labels)))

    fig, ax = plt.subplots(figsize=(8, 8))
    wedges, texts, autotexts = ax.pie(
        sizes, labels=labels, autopct='%1.1f%%',
        colors=colors, startangle=90
    )
    ax.set_title('Client Source Distribution')
    plt.tight_layout()
    path = os.path.join(output_dir, 'charts', 'source_distribution.png')
    plt.savefig(path, dpi=150)
    plt.close()
    return path


def _chart_conversation_length(metrics: dict, output_dir: str) -> str:
    """Chart 5: Conversation length histogram."""
    ops_insight = metrics.get('operational_insights', {})
    conv_stats = ops_insight.get('conversation_length', {})
    total = ops_insight.get('total_messages', 0)
    total_sessions = metrics.get('summary', {}).get('total_sessions', 0)
    if not total or not total_sessions:
        return ''

    avg = conv_stats.get('avg', 0)
    p50 = conv_stats.get('p50', 0)
    p90 = conv_stats.get('p90', 0)

    fig, ax = plt.subplots(figsize=(10, 4))
    ax.text(0.5, 0.7, f'Total Messages: {total:,}', fontsize=14, ha='center', va='center')
    ax.text(0.5, 0.5, f'Avg: {avg}  |  P50: {p50}  |  P90: {p90}', fontsize=12, ha='center', va='center')
    ax.text(0.5, 0.3, f'Max: {conv_stats.get("max", 0)}  |  Min: {conv_stats.get("min", 0)}', fontsize=12, ha='center', va='center')
    ax.axis('off')
    ax.set_title('Conversation Length Summary')
    plt.tight_layout()
    path = os.path.join(output_dir, 'charts', 'conversation_summary.png')
    plt.savefig(path, dpi=150)
    plt.close()
    return path


def _chart_anomaly_summary(metrics: dict, output_dir: str) -> str:
    """Chart 6: Anomaly detection summary."""
    anomaly = metrics.get('anomaly_detection', {})
    confirmed = anomaly.get('confirmed_abuse_count', 0)
    suspected = anomaly.get('suspected_abuse_count', 0)
    total = anomaly.get('total_analyzed_clients', 0)
    normal = max(0, total - confirmed - suspected)

    fig, ax = plt.subplots(figsize=(6, 4))
    categories = ['Normal', 'Suspected', 'Confirmed']
    values = [normal, suspected, confirmed]
    colors = ['#4CAF50', '#FF9800', '#F44336']
    bars = ax.bar(categories, values, color=colors)
    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.3,
                str(val), ha='center', fontsize=11)
    ax.set_ylabel('Client Count')
    ax.set_title('Anomaly Detection Summary')
    plt.tight_layout()
    path = os.path.join(output_dir, 'charts', 'anomaly_summary.png')
    plt.savefig(path, dpi=150)
    plt.close()
    return path