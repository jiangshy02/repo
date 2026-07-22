# 用例示例 — token_platform_ops_analyst

## Case 1: 模型服务质量巡检

**输入**: `--sub-skill latency_analyzer`

**输出摘要**:
```
  Kimi-K2.6: 会话12161 | P50=18.7s | P90=88.6s | P99=1952.5s | ⚠️长尾
  deepseek-v4-flash: 会话1311 | P50=3.7s | P90=20.6s | P99=85.9s | ⚠️长尾
  deepseek-v4-pro: 会话2868 | P50=4.5s | P90=140.2s | P99=14063.3s | ⚠️长尾严重
  
  SLA违规时段: deepseek-v4-pro 连续6小时P90超阈值
  建议: 优先为 minimax-m3 增加部署实例，配置请求超时熔断
```

**复用场景**: 每日/每周服务质量巡检，关注 P90 趋势变化

---

## Case 2: 请求来源分析

**输入**: `--sub-skill source_breakdown`

**输出摘要**:
```
  Agent调用: 12858 (63.4%)
  非Agent调用: 7414 (36.6%)
  
  Top客户端: OpenClaw 39.3% | ClaudeCode 20.4% | OpenCode 20.1%
  Hermes Agent率: 90.9% (最高)
```

**复用场景**: 平台接入方管理，Agent vs API 调用比例监控

---

## Case 3: 异常请求检测

**输入**: `--sub-skill anomaly_detector`

**输出摘要**:
```
  三维交叉验证:
  - ClaudeCode: 频率0.6 语义0.4 行为0.7 → suspected_abuse → manual_review
  - Hermes:     频率0.3 语义0.8 行为0.0 → suspected_abuse → manual_review
  - OpenClaw:   频率0.6 语义0.0 行为0.5 → suspected_abuse → manual_review
```

**复用场景**: 安全事件响应，限流策略调整

---

## Case 4: 意图分布分析

**输入**: `--sub-skill intent_distribution`

**输出摘要**:
```
  Kimi-K2.6: CODE_GEN 49.9% | SYSTEM_TEST 13.2% | DATA_ANALYSIS 6.3%
  deepseek-v4-pro: CODE_GEN 37.4% | DATA_ANALYSIS 10.6% | RAG_QA 10.1%
  glm-5.1: CODE_GEN 11.8% (异常低，待排查)
```

**复用场景**: 模型选型决策，Prompt 模板优化

---

## Case 5: 综合周报

**输入**: 全量分析（无 `--sub-skill`）

**输出摘要**:
```
  Executive Summary
  🔑 核心发现
  1. 模型 minimax-m3 处于严重高压状态 — P99 时延 93922s
  2. Agent 调用占比 63.4%
  3. 检出 3 个可疑客户端
  
  ⚡ 行动建议
  1. 增加部署实例
  2. Agent场景专用资源池
  3. 可疑客户端人工复审
```

**复用场景**: 定期运营报告，管理层汇报