"""Token Platform Log Analyzer — Sub-skill: Ops Insight
运营洞察分析 — 设备/OS分布、高频用户、成本结构
"""

from collections import Counter, defaultdict
from typing import Any
import statistics


def analyze(sessions: list[dict]) -> dict[str, Any]:
    """
    Module 5: Operational insights — OS detection, conversation patterns,
    agent rates, and cost structure estimation.
    """
    os_counter = Counter()
    conversation_lengths = []
    agent_sessions_per_client = defaultdict(int)
    non_agent_sessions_per_client = defaultdict(int)
    model_session_count = Counter()
    hourly_activity = Counter()

    # Detect client patterns inline (avoid circular import)
    for s in sessions:
        conv_len = len(s['messages'])
        conversation_lengths.append(conv_len)
        model_session_count[s['model_name']] += 1

        # Client identification
        client = 'Other'
        for m in s['messages']:
            if m['role'] == 'system':
                c = str(m.get('content', ''))
                if 'Claude Code' in c or 'Claude Agent' in c: client = 'ClaudeCode'; break
                if 'OpenCode' in c or 'opencode' in c.lower(): client = 'OpenCode'; break
                if 'Hermes' in c: client = 'Hermes'; break
                if 'OpenClaw' in c: client = 'OpenClaw'; break
                if 'CodeBuddy' in c: client = 'CodeBuddy'; break
                break

        # Agent vs non-agent
        has_tool = any(
            m.get('role') == 'assistant' and m.get('tool_calls')
            for m in s['messages']
        )
        if has_tool:
            agent_sessions_per_client[client] += 1
        else:
            non_agent_sessions_per_client[client] += 1

        # OS detection from system message env block
        for m in s['messages']:
            if m['role'] == 'system':
                c = str(m.get('content', ''))
                if 'Platform: linux' in c or 'linux' in c.split('\n')[0:5]:
                    os_counter['Linux'] += 1
                elif 'Windows' in c:
                    os_counter['Windows'] += 1
                elif 'macOS' in c or 'Darwin' in c:
                    os_counter['macOS'] += 1
                break

    # Conversation length stats
    lengths_sorted = sorted(conversation_lengths)
    n = len(lengths_sorted)
    conv_stats = {
        "avg": round(statistics.mean(conversation_lengths), 1),
        "p50": lengths_sorted[n // 2] if n else 0,
        "p90": lengths_sorted[int(n * 0.90)] if n else 0,
        "p95": lengths_sorted[int(n * 0.95)] if n else 0,
        "max": max(conversation_lengths) if conversation_lengths else 0,
        "min": min(conversation_lengths) if conversation_lengths else 0,
    }

    # Agent rate by client
    agent_rate_by_client = {}
    all_clients = set(agent_sessions_per_client.keys()) | set(non_agent_sessions_per_client.keys())
    for c in sorted(all_clients):
        agent = agent_sessions_per_client[c]
        non_agent = non_agent_sessions_per_client[c]
        total_c = agent + non_agent
        agent_rate_by_client[c] = {
            "agent": agent,
            "non_agent": non_agent,
            "total": total_c,
            "agent_pct": round(agent / total_c * 100, 1) if total_c else 0,
        }

    # Model session distribution (proxy for cost structure)
    total_sessions = sum(model_session_count.values())
    model_structure = {}
    for model, cnt in model_session_count.most_common():
        model_structure[model] = {
            "sessions": cnt,
            "pct": round(cnt / total_sessions * 100, 1) if total_sessions else 0,
            "estimated_cost_rank": 1 if cnt > 5000 else (2 if cnt > 1000 else 3),
        }

    return {
        "conversation_length": conv_stats,
        "total_messages": sum(conversation_lengths),
        "os_distribution": dict(os_counter.most_common()),
        "agent_rate_by_client": agent_rate_by_client,
        "model_cost_structure": model_structure,
        "key_findings": _generate_findings(conv_stats, os_counter, model_session_count, agent_rate_by_client),
    }


def _generate_findings(conv_stats, os_counter, model_session_count, agent_rate_by_client):
    """Generate operational insights from data."""
    findings = []

    # Conversation depth insight
    if conv_stats["p90"] > 50:
        findings.append({
            "finding": f"对话深度P90={conv_stats['p90']}轮，存在超长交互会话",
            "business_impact": "长对话占用大量推理资源，影响并发能力",
            "suggested_action": "建议对30轮以上对话设置会话超时或上下文压缩机制",
        })

    # OS distribution insight
    total_os = sum(os_counter.values()) if os_counter else 0
    if total_os > 0:
        linux_pct = round(os_counter.get('Linux', 0) / total_os * 100, 1)
        if linux_pct > 70:
            findings.append({
                "finding": f"Linux用户占比{linux_pct}%",
                "business_impact": "表明平台以开发者用户为主，服务端场景多",
                "suggested_action": "建议优先优化Linux端SDK和CLI工具的体验",
            })

    # Model concentration insight
    if model_session_count:
        top_model = model_session_count.most_common(1)[0]
        top_pct = round(top_model[1] / sum(model_session_count.values()) * 100, 1)
        if top_pct > 50:
            findings.append({
                "finding": f"模型 {top_model[0]} 占总请求量 {top_pct}%",
                "business_impact": "单一模型依赖风险高，若该模型故障将影响大部分用户",
                "suggested_action": "建议引入模型A/B测试和故障转移路由策略",
            })

    # Agent rate insight
    high_agent_clients = [
        (c, d['agent_pct']) for c, d in agent_rate_by_client.items()
        if d['agent_pct'] > 80 and d['total'] > 100
    ]
    if high_agent_clients:
        agents_str = ", ".join(f"{c}({p}%)" for c, p in high_agent_clients[:3])
        findings.append({
            "finding": f"Agent使用率>80%的客户端: {agents_str}",
            "business_impact": "Agent场景下Token消耗和调用链更长，成本更高",
            "suggested_action": "对Agent场景提供专门的计费套餐或资源池隔离",
        })

    return findings