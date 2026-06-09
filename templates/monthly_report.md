# Hermes Agent 月度进化评估报告

> 报告周期：{{period}}
> 生成时间：{{generated_at}}
> 评估 Profile：{{profile}}
> 评估模式：{{eval_mode}} (full / dry_run)

---

## 📊 综合评分

```
┌─────────────────────────────────────────────────────────────┐
│                    综合评分：{{total_score}} / 100            │
│                    上月评分：{{prev_total_score}}             │
│                    进化收益：{{delta_total}}                  │
│                    趋势：{{trend_emoji}} {{trend_label}}      │
└─────────────────────────────────────────────────────────────┘
```

### 维度得分一览

| 维度 | 权重 | 本月得分 | 上月得分 | Δ | 状态 |
|------|------|----------|----------|---|------|
| D1: Eval 体系 | 30% | {{d1_score}} | {{d1_prev}} | {{d1_delta}} | {{d1_status}} |
| D2: Tool 评估 | 25% | {{d2_score}} | {{d2_prev}} | {{d2_delta}} | {{d2_status}} |
| D3: Context 工程 | 15% | {{d3_score}} | {{d3_prev}} | {{d3_delta}} | {{d3_status}} |
| D4: 架构设计 | 15% | {{d4_score}} | {{d4_prev}} | {{d4_delta}} | {{d4_status}} |
| D5: 可观测性 | 15% | {{d5_score}} | {{d5_prev}} | {{d5_delta}} | {{d5_status}} |

> 状态图例：🟢 提升 ≥2 | 🟡 持平 (±2) | 🔴 下降 ≥2

---

## 🔍 D1: Eval 体系详情

### 1.1 任务完成率

| 指标 | 数值 |
|------|------|
| 测试用例总数 | {{total_cases}} |
| 成功完成 | {{completed_cases}} |
| 失败 | {{failed_cases}} |
| 跳过 | {{skipped_cases}} |
| **完成率** | **{{completion_rate}}%** |

### 1.2 工具调用准确率

| 指标 | 数值 |
|------|------|
| 总调用次数 | {{total_tool_calls}} |
| 正确调用 | {{correct_calls}} |
| 选错工具 | {{wrong_tool_calls}} |
| 参数错误 | {{wrong_param_calls}} |
| **准确率** | **{{tool_accuracy}}%** |

### 1.3 推理效率

| 指标 | 数值 |
|------|------|
| 平均推理轮数 | {{avg_reasoning_rounds}} |
| 基线轮数 | {{baseline_rounds}} |
| 效率比 | {{reasoning_efficiency}} |

### 1.4 Token 成本

| 指标 | 数值 |
|------|------|
| 总 Token 消耗 | {{total_tokens}} |
| 平均每任务 Token | {{avg_tokens_per_task}} |
| 预估成本 | ${{estimated_cost}} |
| 基线成本 | ${{baseline_cost}} |
| 成本效率比 | {{cost_efficiency}} |

### 1.5 Prompt A/B 对比

| 测试组 | 完成率 | 质量分 | Token 消耗 | 优势方 |
|--------|--------|--------|------------|--------|
| Prompt A (当前) | {{ab_a_completion}}% | {{ab_a_quality}} | {{ab_a_tokens}} | |
| Prompt B (改进) | {{ab_b_completion}}% | {{ab_b_quality}} | {{ab_b_tokens}} | {{ab_winner}} |

---

## 🛠️ D2: Tool 评估详情

### 2.1 工具选择准确率：{{tool_selection_accuracy}}%

| 错误类型 | 次数 | 占比 | 典型案例 |
|----------|------|------|----------|
| 选错工具 | {{wrong_selection}} | {{wrong_selection_pct}}% | {{wrong_selection_example}} |
| 不必要调用 | {{unnecessary_calls}} | {{unnecessary_pct}}% | {{unnecessary_example}} |
| 遗漏调用 | {{missed_calls}} | {{missed_pct}}% | {{missed_example}} |

### 2.2 参数传递正确率：{{param_accuracy}}%

| 错误类型 | 次数 | 示例 |
|----------|------|------|
| 缺失必需参数 | {{missing_params}} | {{missing_example}} |
| 类型不匹配 | {{type_mismatch}} | {{type_example}} |
| 值不合理 | {{invalid_values}} | {{value_example}} |

### 2.3 循环调用检测

| 指标 | 数值 |
|------|------|
| 检测到的循环次数 | {{loop_count}} |
| 最长循环链 | {{max_loop_chain}} |
| 循环调用总次数 | {{loop_total_calls}} |

### 2.4 执行成功率：{{execution_success_rate}}%

---

## 🧠 D3: Context 工程详情

| 子指标 | 得分 | 说明 |
|--------|------|------|
| 检索精确率 | {{ctx_precision}}% | {{ctx_precision_note}} |
| 检索召回率 | {{ctx_recall}}% | {{ctx_recall_note}} |
| 上下文利用率 | {{ctx_utilization}}% | {{ctx_utilization_note}} |
| 记忆一致性 | {{ctx_consistency}}% | {{ctx_consistency_note}} |

---

## 🏗️ D4: 架构设计详情

| 子指标 | 得分 | 说明 |
|--------|------|------|
| 任务分解质量 | {{arch_decomposition}}/4 | {{arch_decomposition_note}} |
| 编排合理性 | {{arch_orchestration}}/4 | {{arch_orchestration_note}} |
| 容错与恢复 | {{arch_fault_tolerance}}/4 | {{arch_fault_tolerance_note}} |
| 可进化性 | {{arch_evolvability}}/3 | {{arch_evolvability_note}} |

---

## 📡 D5: 可观测性详情

| 子指标 | 得分 | 说明 |
|--------|------|------|
| Trace 完整度 | {{obs_trace}}/4 | {{obs_trace_note}} |
| 日志质量 | {{obs_logging}}/4 | {{obs_logging_note}} |
| 指标覆盖率 | {{obs_metrics}}/4 | {{obs_metrics_note}} |
| 故障定位速度 | {{obs_debug_speed}}/3 | {{obs_debug_speed_note}} |

---

## 📈 进化收益分析

### 效率提升

| 指标 | 基线 | 当前 | 提升幅度 |
|------|------|------|----------|
| Token 效率 | {{baseline_token_eff}} | {{current_token_eff}} | {{token_eff_gain}} |
| 平均推理轮数 | {{baseline_rounds}} | {{current_rounds}} | {{rounds_gain}} |
| 任务完成率 | {{baseline_completion}}% | {{current_completion}}% | {{completion_gain}} |

### 稳定性提升

| 指标 | 基线 | 当前 | 提升幅度 |
|------|------|------|----------|
| 错误率 | {{baseline_error_rate}}% | {{current_error_rate}}% | {{error_rate_gain}} |
| 循环调用率 | {{baseline_loop_rate}}% | {{current_loop_rate}}% | {{loop_rate_gain}} |
| 工具执行成功率 | {{baseline_exec_rate}}% | {{current_exec_rate}}% | {{exec_rate_gain}} |

### 投产比

| 指标 | 数值 |
|------|------|
| 综合评分提升 | {{total_delta}} 分 |
| RALPH 进化轮数 | {{evolution_rounds}} |
| 人工审核时间 | {{human_review_hours}}h |
| **投产比** | **{{roi}} 分/小时** |

---

## 🎯 下月优化建议

### 最高优先级（P0）

{{p0_recommendations}}

### 重要改进（P1）

{{p1_recommendations}}

### 可选优化（P2）

{{p2_recommendations}}

---

## 📊 3 个月趋势

```
综合分趋势：
  {{month_1}}: {{score_1}} ████████████████████░░░░ {{score_1}}/100
  {{month_2}}: {{score_2}} ██████████████████████░░ {{score_2}}/100
  {{month_3}}: {{score_3}} ████████████████████████ {{score_3}}/100
```

维度均衡度（标准差）：{{dimension_stddev}} （< 5 为健康）

---

> 本报告由 Hermes Agent 评估框架自动生成
> 框架版本：1.0.0
> 下次评估：{{next_eval_date}}
