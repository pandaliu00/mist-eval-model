# 「迷雾」 — Hermes Agent Comprehensive Evaluation Model

> **MIST**: **M**odel for **I**ntelligent **S**ystem **T**esting
>
> *"Navigating through the mist requires not eliminating it, but building a reliable compass."*

[中文文档](README.zh-CN.md)

---

## Overview

**MIST** is a five-dimensional evaluation framework designed for [Hermes Agent](https://hermes-agent.nousresearch.com) by Nous Research. It quantifies agent capabilities across **efficiency**, **stability**, **architecture**, **context management**, and **observability** — enabling data-driven evolution tracking.

### Key Features

- **Five-Dimensional Scoring** — 100-point scale across 5 weighted dimensions with 18 sub-metrics
- **Real Data Driven** — Queries Hermes `state.db` directly (sessions, messages, tool calls)
- **Monthly Automation** — Cron-based self-check with trend comparison
- **RALPH Integration** — Feeds into the self-referential evolution loop for before/after validation
- **Graceful Degradation** — Falls back to static analysis when data sources are unavailable

---

## Model Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    MIST Evaluation Model v1.0                    │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐
│  │   D1     │  │   D2     │  │   D3     │  │   D4     │  │   D5     │
│  │  Eval    │  │  Tool    │  │ Context  │  │  Arch    │  │  Obs     │
│  │ System   │  │  Eval    │  │   Eng    │  │ Design   │  │  & Debug │
│  │  30%     │  │  25%     │  │  15%     │  │  15%     │  │  15%     │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘  └──────────┘
│       │              │              │              │              │
│       └──────────────┴──────────────┴──────────────┴──────────────┘
│                                 │
│                                 ▼
│              ┌─────────────────────────────────┐
│              │     eval_engine.py (Core)       │
│              │  Data: state.db / skills / env  │
│              └──────────────┬──────────────────┘
│                             │
│              ┌──────────────▼──────────────────┐
│              │   report_generator.py           │
│              │  Output: JSON + Markdown        │
│              └──────────────┬──────────────────┘
│                             │
│              ┌──────────────▼──────────────────┐
│              │   monthly_eval.py               │
│              │  Flow: Eval → Compare → Report  │
│              └─────────────────────────────────┘
```

### Scoring Dimensions

| Dimension | Weight | Sub-Metrics | Data Source |
|-----------|--------|-------------|-------------|
| **D1: Eval System** | 30% | Task completion rate, tool accuracy, reasoning rounds, token cost, A/B comparison | `state.db` sessions/messages |
| **D2: Tool Eval** | 25% | Selection accuracy, parameter correctness, loop detection, execution success | `state.db` messages |
| **D3: Context Eng** | 15% | Retrieval precision/recall, context utilization, memory consistency | memories/ + skills/ dirs |
| **D4: Arch Design** | 15% | Task decomposition, orchestration, fault tolerance, evolvability | skills/ dir scan |
| **D5: Observability** | 15% | Trace completeness, log quality, metrics coverage, debug speed | env vars + state.db |

### Composite Score Formula

```
Score = Σ(dimension_raw_score / dimension_max × 100 × dimension_weight)
```

---

## Quick Start

### Prerequisites

- Python 3.10+
- Hermes Agent installed with at least one profile configured

### Run Full Evaluation

```bash
python3 scripts/eval_engine.py --full --profile dev
```

### Run Monthly Self-Check (Eval + Compare + Report)

```bash
python3 scripts/monthly_eval.py --profile dev --full
```

### Evaluate a Single Dimension

```bash
python3 scripts/eval_engine.py --dimension tool --profile dev --json
python3 scripts/eval_engine.py --dimension context --profile dev --json
python3 scripts/eval_engine.py --dimension architecture --profile dev --json
python3 scripts/eval_engine.py --dimension observability --profile dev --json
python3 scripts/eval_engine.py --dimension eval --profile dev --json
```

### Generate Comparative Report

```bash
python3 scripts/report_generator.py \
  --current eval_reports/eval-LATEST.json \
  --previous eval_reports/eval-PREV.json \
  --output eval_reports/monthly/report-YYYYMM.md
```

---

## Sample Output

```
============================================================
  Hermes Agent Evaluation — Profile: dev
============================================================

  Score: 72.8 / 100

  D1: Eval System    20.7/30  █████████████░░░░░░░  69%
  D2: Tool Eval      19.4/25  ███████████████░░░░░  78%
  D3: Context Eng    11.3/15  ███████████████░░░░░  75%
  D4: Arch Design    13.0/15  █████████████████░░░  87%
  D5: Observability   8.4/15  ███████████░░░░░░░░░  56%
```

---

## Project Structure

```
mist-eval-model/
├── README.md                      # English documentation
├── README.zh-CN.md                # Chinese documentation (中文文档)
├── LICENSE                        # MIT License
├── .gitignore
├── scripts/
│   ├── eval_engine.py             # Five-dimensional scoring engine (core)
│   ├── report_generator.py        # Monthly report generator
│   └── monthly_eval.py            # Monthly self-check integration
├── references/
│   └── eval-model.md              # Detailed model architecture document
└── templates/
    ├── test_cases.json            # 28 test cases across 6 scenarios
    └── monthly_report.md          # Report template
```

---

## Integration with Hermes Ecosystem

### RALPH Self-Referential Evolution Loop

```
RALPH Step 1 → eval_engine --full → baseline score
RALPH Step 3 → [apply improvements]
RALPH Step 4 → eval_engine --full → new score
           → compare: improved → log / degraded → rollback
```

### Darwin Skill Optimization

| Aspect | Darwin (Micro) | MIST (Macro) |
|--------|---------------|--------------|
| Scope | Single SKILL.md | Entire Agent system |
| Rubric | 9-dimension (100 pts) | 5-dimension (100 pts) |
| Method | Hill-climbing + git ratchet | RALPH loop + monthly cadence |
| Validation | Sub-agent blind eval | Real state.db data |

### Cron Automation

```bash
# Monthly self-check — 1st of every month at 09:00
0 9 1 * * python3 monthly_eval.py --profile dev --full
```

---

## Evolution Metrics

| Metric | Formula | Healthy Range |
|--------|---------|---------------|
| Score Trend | `current - previous` | ≥ 0 |
| Dimension Balance | `stddev(normalized scores)` | < 5 |
| Improvement Focus | `Δ of weakest dimension` | > 0 |
| Efficiency Gain | `(current - baseline) / baseline` | > 0 |
| Stability Gain | `(current_error - baseline_error) / baseline_error` | < 0 |
| ROI | `score_delta / review_hours` | > 2 pts/hr |

---

## Detailed Documentation

- [Model Architecture & Test Plan](references/eval-model.md) — Full specification with formulas, data sources, and scoring criteria

---

## Roadmap

| Version | Plan | Goal |
|---------|------|------|
| v1.1 | Dynamic baseline (P50 percentile) | Fairer scoring |
| v1.2 | Automated test case execution | End-to-end validation |
| v1.3 | Langfuse API integration | Real trace data for D5 |
| v1.4 | Cross-profile comparison | Global health dashboard |
| v2.0 | Real-time evaluation | Monthly → per-session |

---

## License

[MIT](LICENSE)

---

> **MIST** — Quantifying evolution, one dimension at a time.
