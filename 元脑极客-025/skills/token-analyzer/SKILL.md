# Token Platform Ops Analyst

基于调用日志的 Token 平台运营数据智能分析。遵循"路由 + 专家子技能"架构，支持按需执行单一分析维度或全量分析。

## 元数据

- **名称:** token_platform_ops_analyst
- **版本:** 1.0.0
- **标签:** ops, analytics, llmops, security
- **定义文件:** `skill_definition.yaml`

## 使用方式

```bash
# 完整分析（所有子技能）
python3 main.py --data <path-to-jsonl> --output <output-dir>

# 单一子技能
python3 main.py --data <path-to-jsonl> --sub-skill latency_analyzer --output <output-dir>

# 跳过图表生成
python3 main.py --data <path-to-jsonl> --no-charts --output <output-dir>
```

## 参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--data` | (必填) | JSONL 日志文件路径 |
| `--output` | `./token-report` | 输出目录 |
| `--sub-skill` | `all` | 子技能名称: `latency_analyzer`, `source_breakdown`, `traffic_pattern`, `intent_distribution`, `anomaly_detector`, `ops_insight`, `report_synthesizer` |
| `--no-charts` | false | 跳过 matplotlib 图表生成 |

## 子技能

| 子技能 | 分析维度 | Schema 参考 |
|--------|----------|-------------|
| `latency_analyzer` | 模型服务质量 P50/P90/P99 | `skill_definition.yaml` → latency_analyzer |
| `source_breakdown` | Agent vs 非Agent 来源分布 | `skill_definition.yaml` → source_breakdown |
| `traffic_pattern` | 时段压力与弹性调度 | `skill_definition.yaml` → traffic_pattern |
| `intent_distribution` | 用户意图分类 (7分类) | `skill_definition.yaml` → intent_classifier |
| `anomaly_detector` | 暴力请求 + 蒸馏检测 (三维交叉验证) | `skill_definition.yaml` → anomaly_detector |
| `ops_insight` | 设备/OS、成本结构、运营发现 | `skill_definition.yaml` → ops_insight |
| `report_synthesizer` | 汇总各子技能输出综合报告 | `skill_definition.yaml` → report_synthesizer |

## 输出文件

| 文件 | 说明 |
|------|------|
| `report.md` | 完整运营分析报告 |
| `metrics.json` | 结构化指标数据 |
| `charts/` | matplotlib 可视化图表 (6张) |

## 数据格式要求

JSONL 文件，每行一个 JSON 对象，包含:
- `conversation_id` — 会话标识
- `model_name` — 模型名称 (如 Kimi-K2.6)
- `times.created_time` / `times.end_time` — ISO 8601 时间戳
- `messages` — 消息数组 (role: system/user/assistant/tool)

## 架构说明

```
skills/token-analyzer/
├── SKILL.md                 # 本文件
├── skill_definition.yaml    # 完整属性定义 (路由+子技能Schema+Guardrails+测试)
├── main.py                  # 入口 + 路由器 + 报告合成器
├── modules/
│   ├── quality.py           # 模型服务质量
│   ├── source.py            # 请求来源分布
│   ├── pressure.py          # 时段压力分布
│   ├── intent.py            # 用户意图分类
│   ├── anomaly.py           # 异常请求识别 (三维交叉验证)
│   └── insights.py          # 运营洞察
├── prompts/
│   ├── intent_classifier.md # 意图分类 LLM Prompt
│   └── anomaly_explainer.md # 异常分析 LLM Prompt
├── chart_generator.py       # matplotlib 图表生成器
└── examples/                # 用例示例
```

## 测试用例

参见 `skill_definition.yaml` → `test_cases` 部分：

1. `latency_analyzer` — P90 延迟分析
2. `report_synthesizer` — 综合周报生成
3. `anomaly_detector` — 蒸馏行为检测
4. 越界问题拒绝

## 依赖

- Python 3.10+
- matplotlib (图表生成，可选)