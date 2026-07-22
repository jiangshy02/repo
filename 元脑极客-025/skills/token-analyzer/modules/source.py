"""Token Platform Log Analyzer — Sub-skill: Source Breakdown
区分智能体与非智能体调用来源
"""

from collections import Counter, defaultdict
from typing import Any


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
    """Identify client source from system message."""
    for m in session['messages']:
        if m['role'] == 'system':
            c = str(m.get('content', ''))
            for name, patterns in CLIENT_PATTERNS:
                for p in patterns:
                    if p in c:
                        return name
            break
    return 'Other'


def has_tool_calls(session: dict) -> bool:
    """Check if session has assistant tool calls (agent behavior)."""
    return any(
        m.get('role') == 'assistant' and m.get('tool_calls')
        for m in session['messages']
    )


def analyze(sessions: list[dict]) -> dict[str, Any]:
    """
    Module 2: Source distribution — agent vs non-agent, per-client breakdown.
    Conforms to skill_definition.yaml source_breakdown output schema.
    """
    client_counter = Counter()
    agent_counts = Counter()
    non_agent_counts = Counter()
    tool_call_counts = Counter()

    for s in sessions:
        client = identify_client(s)
        client_counter[client] += 1
        if has_tool_calls(s):
            agent_counts[client] += 1
        else:
            non_agent_counts[client] += 1
        tc_count = sum(
            1 for m in s['messages']
            if m.get('role') == 'assistant' and m.get('tool_calls')
        )
        tool_call_counts[client] += tc_count

    total = sum(client_counter.values())
    agent_total = sum(agent_counts.values())
    non_agent_total = sum(non_agent_counts.values())

    source_distribution = {}
    top_agents = []
    for client, count in client_counter.most_common():
        pct = round(count / total * 100, 1) if total else 0
        agent_pct = round(agent_counts[client] / count * 100, 1) if count else 0
        source_distribution[client] = {
            "sessions": count,
            "pct": pct,
            "agent_sessions": agent_counts[client],
            "non_agent_sessions": non_agent_counts[client],
            "agent_pct": agent_pct,
            "total_tool_calls": tool_call_counts[client],
        }
        top_agents.append({
            "agent_name": client,
            "sessions": count,
            "pct": pct,
            "tool_calls": tool_call_counts[client],
        })

    # Agent vs Non-Agent classification for intent analysis
    agent_session_ids = set()
    non_agent_session_ids = set()
    for i, s in enumerate(sessions):
        if has_tool_calls(s):
            agent_session_ids.add(i)
        else:
            non_agent_session_ids.add(i)

    return {
        "source_distribution": source_distribution,
        "agent_sessions": agent_total,
        "agent_pct": round(agent_total / total * 100, 1) if total else 0,
        "non_agent_sessions": non_agent_total,
        "non_agent_pct": round(non_agent_total / total * 100, 1) if total else 0,
        "total_sessions": total,
        "top_agents": top_agents,
        "integration_health": (
            "健康" if agent_total / total > 0.5
            else "需关注"
        ),
        "_agent_session_indices": agent_session_ids,
        "_non_agent_session_indices": non_agent_session_ids,
    }