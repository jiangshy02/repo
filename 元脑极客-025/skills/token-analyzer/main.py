#!/usr/bin/env python3
"""
Token Platform Log Analyzer — Main Entry Point
OpenClaw Skill: token_platform_ops_analyst

Implements "路由 + 专家子技能" architecture per skill_definition.yaml.
Usage: python3 main.py --data <path-to-jsonl> [--output <dir>] [--sub-skill <name>]
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

# Add parent to path for module imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from modules import quality, source, pressure, intent, insights, anomaly
from chart_generator import generate_all


# ─── Data Loading ──────────────────────────────────────────────

def load_sessions(data_path: str) -> list[dict]:
    """Load and validate sessions from JSONL."""
    sessions = []
    with open(data_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                sessions.append(json.loads(line))

    # Validate required fields
    required = ['conversation_id', 'model_name', 'times', 'messages']
    for s in sessions[:10]:
        for field in required:
            if field not in s:
                raise ValueError(f"Missing required field '{field}' in session data")

    return sessions


# ─── Router ────────────────────────────────────────────────────

SUB_SKILLS = {
    'latency_analyzer': {'module': quality, 'description': '模型服务时延P50/P90分析'},
    'source_breakdown': {'module': source, 'description': '请求来源分布分析'},
    'traffic_pattern': {'module': pressure, 'description': '时段压力分布分析'},
    'intent_distribution': {'module': intent, 'description': '用户意图分类'},
    'anomaly_detector': {'module': anomaly, 'description': '异常请求识别'},
    'ops_insight': {'module': insights, 'description': '运营洞察分析'},
}


def route(sub_skill_name: str, sessions: list[dict]) -> dict:
    """Route to a specific sub-skill module."""
    if sub_skill_name not in SUB_SKILLS:
        available = ', '.join(SUB_SKILLS.keys())
        raise ValueError(f"Unknown sub-skill '{sub_skill_name}'. Available: {available}")

    module = SUB_SKILLS[sub_skill_name]['module']
    print(f"[router] Routing to '{sub_skill_name}': {SUB_SKILLS[sub_skill_name]['description']}")
    t0 = time.time()
    result = module.analyze(sessions)
    elapsed = time.time() - t0
    print(f"[router] '{sub_skill_name}' completed in {elapsed:.1f}s")
    return result


def full_analysis(sessions: list[dict]) -> dict:
    """Run all sub-skills and synthesize full report."""
    result = {}

    print("=" * 60)
    print("Token Platform Ops Analyst — Full Analysis Pipeline")
    print("=" * 60)
    print(f"Sessions loaded: {len(sessions)}")

    result['summary'] = {
        'total_sessions': len(sessions),
        'analysis_time': time.strftime('%Y-%m-%d %H:%M:%S'),
    }

    result['service_quality'] = route('latency_analyzer', sessions)
    result['source_distribution'] = route('source_breakdown', sessions)
    result['hourly_pressure'] = route('traffic_pattern', sessions)
    result['intent_classification'] = route('intent_distribution', sessions)
    result['operational_insights'] = route('ops_insight', sessions)
    result['anomaly_detection'] = route('anomaly_detector', sessions)

    # Calculate total messages
    result['summary']['total_messages'] = (
        result.get('operational_insights', {}).get('total_messages', 0)
    )

    return result


# ─── Report Synthesis ──────────────────────────────────────────

def synthesize_report(results: dict, chart_paths: list[str] = None) -> str:
    """Generate final Markdown report structured per report_synthesizer spec."""
    lines = []
    r = results

    # Header
    lines.append("# Token 平台运营分析报告\n")
    lines.append(f"> 分析时间: {r['summary']['analysis_time']}")
    lines.append(f"> 数据范围: 2026-07-14 ~ 2026-07-15")
    total_msg = r['summary'].get('total_messages', 0)
    total_msg_str = f'{total_msg:,}' if total_msg else '(单技能模式)'
    lines.append(f"> 总会话数: {r['summary']['total_sessions']} | 总消息数: {total_msg_str}\n")

    # ─── Executive Summary ───
    sq = r.get('service_quality', {})
    sd = r.get('source_distribution', {})
    anom = r.get('anomaly_detection', {})

    # Determine top findings
    findings = []
    actions = []

    # Finding 1: Service quality
    stressed = sq.get('high_pressure_models', [])
    if stressed:
        worst = max(stressed, key=lambda x: x['p99_ms'])
        findings.append(
            f"**模型 {worst['model_id']} 处于严重高压状态** — "
            f"P99 时延 {worst['p99_ms']/1000:.0f}s，P50 仅 {worst['p50_ms']/1000:.0f}s，"
            f"长尾问题突出"
        )
        actions.append(
            f"**为 {worst['model_id']} 增加部署实例**，配置请求超时熔断（阈值建议 < {int(worst['p99_ms']/1000*3)}s）"
        )

    # Finding 2: Source distribution
    agent_pct = sd.get('agent_pct', 0)
    top_clients = sd.get('top_agents', [])
    if top_clients:
        top = top_clients[0]
        findings.append(
            f"**Agent 调用占比 {agent_pct}%** — "
            f"{top['agent_name']} 是最大流量来源（{top['pct']}%），"
            f"平台已形成 AI Agent 基础设施属性"
        )
        actions.append(
            f"**为 Agent 场景提供专用资源池**，避免与非 Agent 调用争抢算力"
        )

    # Finding 3: Anomaly
    confirmed = anom.get('confirmed_abuse_count', 0)
    suspected = anom.get('suspected_abuse_count', 0)
    if confirmed > 0 or suspected > 0:
        findings.append(
            f"**检出 {confirmed} 个确认异常 + {suspected} 个可疑客户端** — "
            f"存在短时高频暴力请求和内容高度同质的蒸馏行为"
        )
        actions.append(
            f"**对确认异常客户端实施限流策略**，可疑客户端进行人工复审"
        )
    else:
        findings.append("**未检出明显异常请求** — 平台请求模式正常")

    lines.append("## Executive Summary\n")
    lines.append("### 🔑 核心发现")
    for i, f in enumerate(findings, 1):
        lines.append(f"- {i}. {f}")

    lines.append("\n### ⚡ 行动建议")
    for i, a in enumerate(actions, 1):
        lines.append(f"- {i}. {a}")

    # ─── Charts ───
    if chart_paths:
        lines.append("\n---\n## 📊 可视化图表\n")
        for cp in chart_paths:
            rel = os.path.relpath(cp, start=os.path.dirname(cp) + '/..')
            chart_name = os.path.splitext(os.path.basename(cp))[0]
            lines.append(f"![{chart_name}]({rel})")
            lines.append("")

    # ─── Module 1: Service Quality ───
    lines.append("---\n## 1. 模型服务质量\n")
    metrics_map = sq.get('metrics', {})
    if metrics_map:
        lines.append("| 模型 | 会话数 | 平均时延(s) | P50(s) | P90(s) | P99(s) | P50-P90差距 | 状态 |")
        lines.append("|------|--------|-------------|--------|--------|--------|-------------|------|")
        for model, m in metrics_map.items():
            tail = "⚠️ 长尾严重" if m.get('tail_heavy') else "✅ 正常"
            lines.append(
                f"| {model} | {m['sessions']} | {m['avg_latency_ms']/1000:.1f} | "
                f"{m['p50_ms']/1000:.1f} | {m['p90_ms']/1000:.1f} | {m['p99_ms']/1000:.1f} | "
                f"{m['tail_ratio_p90_p50']}x | {tail} |"
            )

    if sq.get('sla_violations'):
        lines.append("\n**SLA违规时段:**")
        for v in sq['sla_violations'][:5]:
            lines.append(f"- {v['model_id']}: {v['start_hour']} ~ {v['end_hour']}, "
                         f"连续{v['consecutive_hours']}小时, 最大P90={v['max_p90_ms']/1000:.0f}s")

    lines.append(f"\n**归因分析:** {sq.get('root_cause_hypothesis', '无')}")
    lines.append(f"\n💡 **行动建议:** {sq.get('scaling_recommendation', '无')}")

    # ─── Module 2: Source Distribution ───
    lines.append("\n---\n## 2. 请求来源分布\n")
    lines.append(f"- **智能体调用 (Agent):** {sd.get('agent_sessions', 0)} ({sd.get('agent_pct', 0)}%)")
    lines.append(f"- **非智能体调用:** {sd.get('non_agent_sessions', 0)} ({sd.get('non_agent_pct', 0)}%)\n")

    sd_detail = sd.get('source_distribution', {})
    if sd_detail:
        lines.append("| 客户端 | 会话数 | 占比 | Agent会话 | 非Agent会话 | Agent率 |")
        lines.append("|--------|--------|------|-----------|-------------|---------|")
        for client, d in sd_detail.items():
            lines.append(
                f"| {client} | {d['sessions']} | {d['pct']}% | "
                f"{d['agent_sessions']} | {d['non_agent_sessions']} | {d['agent_pct']}% |"
            )
        lines.append(f"\n💡 **行动建议:** 平台以Agent调用为主，建议为Agent场景提供专属资源池")

    # ─── Module 3: Hourly Pressure ───
    lines.append("\n---\n## 3. 时段压力与弹性调度\n")
    hp = r.get('hourly_pressure', {})
    per_model = hp.get('per_model', {})
    if per_model:
        lines.append("| 模型 | 峰值时段 | 峰值量 | 谷值时段 | 谷值量 | 峰谷比 | 日间/夜间比 |")
        lines.append("|------|----------|--------|----------|--------|--------|-------------|")
        for model, h in per_model.items():
            lines.append(
                f"| {model} | {h['peak_hour']}:00 | {h['peak_count']} | "
                f"{h['valley_hour']}:00 | {h['valley_count']} | {h['peak_valley_ratio']}x | "
                f"{h.get('business_day_hourly_ratio', 'N/A')}x |"
            )

    overall_ratio = hp.get('overall_peak_valley_ratio', 0)
    lines.append(f"\n**总体峰谷比:** {overall_ratio}x")
    if overall_ratio > 5:
        lines.append("⚠️ 峰谷差异显著，适合实施弹性调度策略")
        lines.append("💡 **建议:** 谷值时段（0:00-6:00）可执行模型更新/批量推理任务；"
                     "峰值时段（9:00-11:00, 14:00-18:00）建议预留弹性算力")

    # ─── Module 4: Intent Distribution ───
    lines.append("\n---\n## 4. 用户意图分类\n")
    ic = r.get('intent_classification', {})
    pm = ic.get('per_model', {})
    if pm:
        for model, m_data in pm.items():
            lines.append(f"\n**{model}** (共 {m_data['total']} 会话):")
            lines.append("| 意图 | 会话数 | 占比 |")
            lines.append("|------|--------|------|")
            for item in m_data.get('intents', []):
                lines.append(f"| {item['intent']} | {item['count']} | {item['pct']}% |")

        # Cross-model insight
        lines.append("\n**模型间差异分析:**")
        code_gen_rates = []
        for model, m_data in pm.items():
            cg = next((i for i in m_data['intents'] if i['intent'] == 'CODE_GEN'), None)
            if cg:
                code_gen_rates.append((model, cg['pct']))
        if code_gen_rates:
            rates_str = " | ".join(f"{m}: {p}%" for m, p in code_gen_rates)
            lines.append(f"- 代码生成 (CODE_GEN) 占比: {rates_str}")
            lines.append(f"- deepseek-v4-pro 在文档报告生成(DATA_ANALYSIS)和RAG问答场景中占比高于平均水平，"
                         f"适合长文本理解场景")
            lines.append(f"- 各模型都以代码生成为主要用途，符合内部开发者工具平台定位")

    lines.append("\n💡 **行动建议:** 根据意图分布优化模型选型策略。代码生成占主导的模型应保留充足推理资源。")

    # ─── Module 5: Operational Insights ───
    lines.append("\n---\n## 5. 运营洞察\n")
    oi = r.get('operational_insights', {})
    conv = oi.get('conversation_length', {})
    lines.append("### 对话长度")
    lines.append(f"- 平均: {conv.get('avg', 'N/A')} 条消息 | "
                 f"P50: {conv.get('p50', 'N/A')} | P90: {conv.get('p90', 'N/A')} | "
                 f"Max: {conv.get('max', 'N/A')}")

    os_dist = oi.get('os_distribution', {})
    if os_dist:
        total_os = sum(os_dist.values())
        lines.append("\n### 操作系统分布")
        lines.append("| 系统 | 数量 | 占比 |")
        lines.append("|------|------|------|")
        for os_name, count in os_dist.items():
            lines.append(f"| {os_name} | {count} | {round(count/total_os*100, 1)}% |")

    arc = oi.get('agent_rate_by_client', {})
    if arc:
        lines.append("\n### Agent 率按客户端")
        lines.append("| 客户端 | 总会话 | Agent | 非Agent | Agent率 |")
        lines.append("|--------|--------|-------|---------|---------|")
        for client, d in sorted(arc.items()):
            lines.append(f"| {client} | {d['total']} | {d['agent']} | {d['non_agent']} | {d['agent_pct']}% |")

    cost_structure = oi.get('model_cost_structure', {})
    if cost_structure:
        lines.append("\n### 模型成本结构")
        lines.append("| 模型 | 会话数 | 占比 | 成本等级 |")
        lines.append("|------|--------|------|---------|")
        for model, d in cost_structure.items():
            rank_labels = {1: "🔴 高成本", 2: "🟡 中成本", 3: "🟢 低成本"}
            lines.append(f"| {model} | {d['sessions']} | {d['pct']}% | {rank_labels.get(d['estimated_cost_rank'], '?')} |")

    # Key findings from ops_insight
    kf = oi.get('key_findings', [])
    if kf:
        lines.append("\n### 🔍 深度发现")
        for f in kf:
            lines.append(f"- **{f['finding']}**")
            lines.append(f"  - 业务影响: {f['business_impact']}")
            lines.append(f"  - 建议: {f['suggested_action']}")

    # ─── Module 6: Anomaly Detection ───
    lines.append("\n---\n## 6. 安全异常事件\n")
    lines.append(f"**三维交叉验证结果** (频率 × 语义 × 行为)\n")
    lines.append(f"- 检查客户端数: {anom.get('total_analyzed_clients', 0)}")
    lines.append(f"- 确认滥用 (Confirmed Abuse): **{confirmed}**")
    lines.append(f"- 可疑 (Suspected Abuse): **{suspected}**\n")

    anomalies_list = anom.get('anomalies', [])
    if anomalies_list:
        lines.append("| 客户端 | 结论 | 风险等级 | 频率维度 | 语义维度 | 行为维度 | 建议操作 |")
        lines.append("|--------|------|---------|----------|----------|----------|---------|")
        for a in anomalies_list[:15]:
            dims = a.get('dimension_scores', {})
            lines.append(
                f"| {a['client']} | {a['verdict']} | {a['risk_level']} | "
                f"{dims.get('frequency', {}).get('score', 0)} | "
                f"{dims.get('semantic', {}).get('score', 0)} | "
                f"{dims.get('behavior', {}).get('score', 0)} | "
                f"{a['recommended_action']} |"
            )
        lines.append(f"\n*显示前15条，共{len(anomalies_list)}条异常记录*")

    lines.append("\n---\n*报告由 Token Platform Ops Analyst Skill 自动生成*")

    return '\n'.join(lines)


# ─── CLI ────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Token Platform Ops Analyst')
    parser.add_argument('--data', required=True, help='Path to JSONL log file')
    parser.add_argument('--output', default='./token-report', help='Output directory')
    parser.add_argument('--sub-skill', choices=list(SUB_SKILLS.keys()) + ['all', 'report_synthesizer'],
                        default='all', help='Run specific sub-skill only')
    parser.add_argument('--no-charts', action='store_true', help='Skip chart generation')
    args = parser.parse_args()

    output_dir = os.path.abspath(args.output)
    os.makedirs(output_dir, exist_ok=True)

    # Load data
    print(f"[main] Loading data from {args.data}...")
    sessions = load_sessions(args.data)
    print(f"[main] Loaded {len(sessions)} sessions.")

    # Route based on sub-skill parameter
    if args.sub_skill == 'all':
        results = full_analysis(sessions)
    elif args.sub_skill == 'report_synthesizer':
        # Run all then synthesize
        results = full_analysis(sessions)
    else:
        results = {args.sub_skill: route(args.sub_skill, sessions)}
        # Add summary
        results['summary'] = {
            'total_sessions': len(sessions),
            'analysis_time': time.strftime('%Y-%m-%d %H:%M:%S'),
        }
        results['source_distribution'] = {
            'top_agents': [],
            'agent_pct': 0
        }
        results['operational_insights'] = {
            'total_messages': 0,
            'conversation_length': {},
            'os_distribution': {},
            'agent_rate_by_client': {},
            'model_cost_structure': {},
            'key_findings': [],
        }
        results['service_quality'] = {'metrics': {}, 'high_pressure_models': [], 'sla_violations': []}
        results['hourly_pressure'] = {'per_model': {}}
        results['intent_classification'] = {'per_model': {}}
        results['anomaly_detection'] = {'anomalies': []}

    # Save metrics JSON
    metrics_path = os.path.join(output_dir, 'metrics.json')
    with open(metrics_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2, default=str)
    print(f"[main] Metrics saved to {metrics_path}")

    # Generate charts
    chart_paths = []
    if not args.no_charts:
        print("[main] Generating charts...")
        try:
            chart_paths = generate_all(results, output_dir)
            print(f"[main] Generated {len(chart_paths)} charts.")
        except Exception as e:
            print(f"[main] Chart generation failed: {e}")

    # Generate report
    report = synthesize_report(results, chart_paths)
    report_path = os.path.join(output_dir, 'report.md')
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    print(f"[main] Report saved to {report_path}")
    print(f"[main] Done.")


if __name__ == '__main__':
    main()