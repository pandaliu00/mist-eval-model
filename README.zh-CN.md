# 「迷雾」— Hermes Agent 综合评估模型

> **MIST**：**M**odel for **I**ntelligent **S**ystem **T**esting
>
> *"在迷雾中航行，需要的不是消除迷雾，而是建立可靠的罗盘。"*

[English](README.md)

---

## 概述

**迷雾**是为 [Hermes Agent](https://hermes-agent.nousresearch.com)（Nous Research）设计的五维综合评估框架。它从**效率、稳定性、架构、上下文管理、可观测性**五个维度量化 Agent 能力，实现数据驱动的进化追踪。

### 核心特性

- **五维评分体系** — 100 分制，5 个加权维度，18 个子指标
- **真实数据驱动** — 直接查询 Hermes `state.db`（sessions、messages、tool calls）
- **月度自动化** — Cron 定时自检，自动生成趋势对比报告
- **RALPH 进化集成** — 对接自引用进化循环，量化每次改进的收益
- **优雅降级** — 数据不可用时自动降级为静态分析，不会崩溃

---

## 模型架构

```
┌─────────────────────────────────────────────────────────────────┐
│                    「迷雾」评估模型 v1.0                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐
│  │   D1     │  │   D2     │  │   D3     │  │   D4     │  │   D5     │
│  │  Eval    │  │  Tool    │  │ Context  │  │  Arch    │  │  Obs     │
│  │  体系    │  │  评估    │  │  工程    │  │  设计    │  │  可观测  │
│  │  30%    │  │  25%    │  │  15%    │  │  15%    │  │  15%    │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘  └──────────┘
│       │              │              │              │              │
│       └──────────────┴──────────────┴──────────────┴──────────────┘
│                                 │
│                                 ▼
│              ┌─────────────────────────────────┐
│              │     eval_engine.py（核心引擎）   │
│              │  数据源: state.db / skills / env │
│              └──────────────┬──────────────────┘
│                             │
│              ┌──────────────▼──────────────────┐
│              │   report_generator.py           │
│              │  输出: JSON + Markdown 报告     │
│              └──────────────┬──────────────────┘
│                             │
│              ┌──────────────▼──────────────────┐
│              │   monthly_eval.py               │
│              │  流程: 评估 → 对比 → 报告       │
│              └─────────────────────────────────┘
```

### 评分维度

| 维度 | 权重 | 子指标 | 数据来源 |
|------|------|--------|----------|
| **D1: Eval 体系** | 30% | 任务完成率、工具准确率、推理轮数、Token 成本、A/B 对比 | `state.db` sessions/messages |
| **D2: Tool 评估** | 25% | 选择准确率、参数正确率、循环调用检测、执行成功率 | `state.db` messages |
| **D3: Context 工程** | 15% | 检索精确率/召回率、上下文利用率、记忆一致性 | memories/ + skills/ 目录 |
| **D4: 架构设计** | 15% | 任务分解质量、编排合理性、容错恢复、可进化性 | skills/ 目录扫描 |
| **D5: 可观测性** | 15% | Trace 完整度、日志质量、指标覆盖率、故障定位速度 | 环境变量 + state.db |

### 综合评分公式

```
综合评分 = Σ(维度原始分 / 维度满分 × 100 × 维度权重)
```

---

## 快速开始

### 环境要求

- Python 3.10+
- 已安装 Hermes Agent 并至少配置一个 profile

### 运行完整评估

```bash
python3 scripts/eval_engine.py --full --profile dev
```

### 运行月度自检（评估 + 对比 + 报告）

```bash
python3 scripts/monthly_eval.py --profile dev --full
```

### 单维度评估

```bash
python3 scripts/eval_engine.py --dimension tool --profile dev --json
python3 scripts/eval_engine.py --dimension context --profile dev --json
python3 scripts/eval_engine.py --dimension architecture --profile dev --json
python3 scripts/eval_engine.py --dimension observability --profile dev --json
python3 scripts/eval_engine.py --dimension eval --profile dev --json
```

### 生成对比报告

```bash
python3 scripts/report_generator.py \
  --current eval_reports/eval-LATEST.json \
  --previous eval_reports/eval-PREV.json \
  --output eval_reports/monthly/report-YYYYMM.md
```

---

## 输出示例

```
============================================================
  Hermes Agent 综合评估 — Profile: dev
============================================================

  📊 综合评分: 72.8 / 100

  D1: Eval 体系    20.7/30  █████████████░░░░░░░  69%
  D2: Tool 评估    19.4/25  ███████████████░░░░░  78%
  D3: Context 工程  11.3/15  ███████████████░░░░░  75%
  D4: 架构设计      13.0/15  █████████████████░░░  87%
  D5: 可观测性       8.4/15  ███████████░░░░░░░░░  56%
```

---

## 项目结构

```
mist-eval-model/
├── README.md                      # 英文文档
├── README.zh-CN.md                # 中文文档
├── LICENSE                        # MIT 许可证
├── .gitignore
├── scripts/
│   ├── eval_engine.py             # 五维评分引擎（核心）
│   ├── report_generator.py        # 月度报告生成器
│   └── monthly_eval.py            # 月度自检集成脚本
├── references/
│   └── eval-model.md              # 详细模型架构文档
└── templates/
    ├── test_cases.json            # 28 个标准测试用例（6 类场景）
    └── monthly_report.md          # 报告模板
```

---

## 与 Hermes 生态集成

### RALPH 自引用进化循环

```
RALPH Step 1 → eval_engine --full → 基线分数
RALPH Step 3 → [执行改进]
RALPH Step 4 → eval_engine --full → 新分数
           → 对比：提升 → 记录 / 下降 → 回滚
```

### Darwin 技能优化

| 维度 | Darwin（微观） | 迷雾（宏观） |
|------|---------------|-------------|
| 评估对象 | 单个 SKILL.md | 整个 Agent 系统 |
| 评分体系 | 9 维 Rubric（100 分） | 5 维模型（100 分） |
| 优化方式 | Hill-climbing + git ratchet | RALPH 循环 + 月度节律 |
| 验证方式 | 子 Agent 盲评 | state.db 真实数据 |

### Cron 自动化

```bash
# 月度自检 — 每月 1 日 09:00
0 9 1 * * python3 monthly_eval.py --profile dev --full
```

---

## 进化收益度量

| 指标 | 公式 | 健康范围 |
|------|------|----------|
| 综合分趋势 | `本月分 - 上月分` | ≥ 0 |
| 维度均衡度 | `stddev(归一化分)` | < 5 |
| 改进聚焦度 | `最弱维度的 Δ` | > 0 |
| 效率提升率 | `(当前 - 基线) / 基线` | > 0 |
| 稳定性提升率 | `(当前错误率 - 基线) / 基线` | < 0 |
| 投产比 | `综合分 Δ / 审核时间(h)` | > 2 分/小时 |

---

## 详细文档

- [模型架构与测试方案](references/eval-model.md) — 完整规范，含公式、数据源、评分标准

---

## 演进路线

| 版本 | 计划 | 目标 |
|------|------|------|
| v1.1 | 动态基线（P50 分位数） | 更公平的评分 |
| v1.2 | 测试用例自动执行 | 端到端验证 |
| v1.3 | Langfuse API 集成 | D5 真实 Trace 数据 |
| v1.4 | 跨 Profile 对比 | 全局健康视图 |
| v2.0 | 实时评估 | 月度 → 每次 session |

---

## 许可证

[MIT](LICENSE)

---

> **迷雾** — 让每一次进化都有据可查，每一分提升都能量化。
