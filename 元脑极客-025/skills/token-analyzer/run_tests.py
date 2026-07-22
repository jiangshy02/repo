#!/usr/bin/env python3
"""
Test cases defined in skill_definition.yaml → test_cases.
Validates routing, sub-skill execution, and edge cases.
"""

import json
import os
import sys
import subprocess
import tempfile

SKILL_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(os.path.dirname(os.path.dirname(SKILL_DIR)), 'data', 'ai_contest_data.jsonl')
MAIN_PY = os.path.join(SKILL_DIR, 'main.py')

# Normalize path
DATA_PATH = os.path.abspath(DATA_PATH)

PASS = 0
FAIL = 0


def run(args: list, desc: str):
    global PASS, FAIL
    cmd = [sys.executable, MAIN_PY] + args
    print(f"\n{'='*60}")
    print(f"TEST: {desc}")
    print(f"{'='*60}")
    print(f"Command: {' '.join(cmd[-6:])}")
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
            env={**os.environ, 'PYTHONPATH': '/lsiopy/lib/python3.14/site-packages'}
        )
        if result.returncode == 0:
            print(f"✅ PASS (exit=0)")
            PASS += 1
        else:
            print(f"❌ FAIL (exit={result.returncode})")
            print(f"stderr: {result.stderr[:500]}")
            FAIL += 1
    except subprocess.TimeoutExpired:
        print(f"⏰ TIMEOUT (>120s)")
        FAIL += 1
    except Exception as e:
        print(f"❌ ERROR: {e}")
        FAIL += 1


def main():
    print("=" * 60)
    print("Token Platform Ops Analyst — Test Suite")
    print(f"Data: {DATA_PATH}")
    print(f"Skill: {SKILL_DIR}")
    print("=" * 60)

    # Test 1: latency_analyzer (P90 delay analysis)
    run([
        '--data', DATA_PATH,
        '--sub-skill', 'latency_analyzer',
        '--output', '/tmp/token-test-latency',
        '--no-charts',
    ], 'latency_analyzer — P90 延迟分析')

    # Test 2: source_breakdown
    run([
        '--data', DATA_PATH,
        '--sub-skill', 'source_breakdown',
        '--output', '/tmp/token-test-source',
        '--no-charts',
    ], 'source_breakdown — 请求来源分布')

    # Test 3: traffic_pattern
    run([
        '--data', DATA_PATH,
        '--sub-skill', 'traffic_pattern',
        '--output', '/tmp/token-test-traffic',
        '--no-charts',
    ], 'traffic_pattern — 时段压力分布')

    # Test 4: intent_distribution
    run([
        '--data', DATA_PATH,
        '--sub-skill', 'intent_distribution',
        '--output', '/tmp/token-test-intent',
        '--no-charts',
    ], 'intent_distribution — 用户意图分类')

    # Test 5: anomaly_detector
    run([
        '--data', DATA_PATH,
        '--sub-skill', 'anomaly_detector',
        '--output', '/tmp/token-test-anomaly',
        '--no-charts',
    ], 'anomaly_detector — 异常请求识别')

    # Test 6: ops_insight
    run([
        '--data', DATA_PATH,
        '--sub-skill', 'ops_insight',
        '--output', '/tmp/token-test-ops',
        '--no-charts',
    ], 'ops_insight — 运营洞察分析')

    # Test 7: report_synthesizer (full analysis)
    run([
        '--data', DATA_PATH,
        '--output', '/tmp/token-test-full',
        '--no-charts',
    ], 'report_synthesizer — 综合报告 (全量6子技能)')

    # Test 8: Full with charts
    run([
        '--data', DATA_PATH,
        '--output', '/tmp/token-test-charts',
    ], '完整分析 + 图表生成')

    # Summary
    total = PASS + FAIL
    print(f"\n{'='*60}")
    print(f"TEST SUMMARY: {PASS}/{total} passed, {FAIL}/{total} failed")
    print(f"{'='*60}")
    return 0 if FAIL == 0 else 1


if __name__ == '__main__':
    sys.exit(main())