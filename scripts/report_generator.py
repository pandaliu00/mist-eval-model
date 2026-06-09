#!/usr/bin/env python3
"""
Hermes Agent 月度进化评估报告生成器

用法：
  python report_generator.py --current eval-202606.json --previous eval-202605.json
  python report_generator.py --current eval-202606.json  # 首次评估，无历史
  python report_generator.py --history reports/  # 从历史目录生成趋势
"""

import argparse
import json
import math
import os
import sys
from datetime import datetime
from pathlib import Path


def load_json(path: str) -> dict:
    """加载 JSON 文件"""
    with open(path, "r") as f:
        return json.load(f)


def calc_delta(current: float, previous: float) -> tuple[float, str]:
    """计算变化量和趋势"""
    delta = current - previous
    if delta > 2:
        return delta, "🟢 提升"
    elif delta < -2:
        return delta, "🔴 下降"
    else:
        return delta, "🟡 持平"


def calc_pct_change(current: float, previous: float) -> str:
    """计算百分比变化"""
    if previous == 0:
        return "N/A"
    pct = ((current - previous) / previous) * 100
    sign = "+" if pct > 0 else ""
    return f"{sign}{pct:.1f}%"


def generate_report(current: dict, previous: dict = None) -> str:
    """生成月度报告"""
    now = datetime.now()
    metadata = current.get("metadata", {})
    summary = current.get("summary", {})
    dimensions = current.get("dimensions", {})

    # 上月数据
    prev_summary = previous.get("summary", {}) if previous else {}
    prev_dims = previous.get("dimensions", {}) if previous else {}

    total_score = summary.get("total_score", 0)
    prev_total = prev_summary.get("total_score", 0)
    total_delta, total_trend = calc_delta(total_score, prev_total) if previous else (0, "首次评估")

    # 维度标签
    dim_labels = {
        "eval_system": ("D1: Eval 体系", 30),
        "tool_eval": ("D2: Tool 评估", 25),
        "context_eng": ("D3: Context 工程", 15),
        "architecture": ("D4: 架构设计", 15),
        "observability": ("D5: 可观测性", 15),
    }

    # 构建报告
    lines = []
    lines.append("# Hermes Agent 月度进化评估报告\n")
    lines.append(f"> 报告周期：{now.strftime('%Y年%m月')}")
    lines.append(f"> 生成时间：{now.isoformat()}")
    lines.append(f"> 评估 Profile：{metadata.get('profile', 'unknown')}")
    lines.append(f"> 评估模式：{metadata.get('eval_mode', 'unknown')}\n")

    # 综合评分
    lines.append("---\n")
    lines.append("## 📊 综合评分\n")
    lines.append("```")
    lines.append(f"┌─────────────────────────────────────────────────────────────┐")
    lines.append(f"│                    综合评分：{total_score} / 100                    │")
    if previous:
        lines.append(f"│                    上月评分：{prev_total}                        │")
        lines.append(f"│                    进化收益：{'+' if total_delta > 0 else ''}{total_delta:.1f}                       │")
    lines.append(f"│                    趋势：{total_trend}                      │")
    lines.append(f"└─────────────────────────────────────────────────────────────┘")
    lines.append("```\n")

    # 维度得分一览
    lines.append("### 维度得分一览\n")
    lines.append("| 维度 | 权重 | 本月得分 | 上月得分 | Δ | 状态 |")
    lines.append("|------|------|----------|----------|---|------|")

    for dim_key, (label, max_score) in dim_labels.items():
        dim_data = dimensions.get(dim_key, {})
        dim_score = dim_data.get("total_score", 0)
        prev_dim_score = prev_dims.get(dim_key, {}).get("total_score", 0) if previous else 0

        if previous:
            delta, status = calc_delta(dim_score, prev_dim_score)
            delta_str = f"{'+' if delta > 0 else ''}{delta:.1f}"
        else:
            delta_str = "N/A"
            status = "首次评估"

        lines.append(f"| {label} | {max_score}% | {dim_score:.1f} | {prev_dim_score:.1f} | {delta_str} | {status} |")

    lines.append("")
    lines.append("> 状态图例：🟢 提升 ≥2 | 🟡 持平 (±2) | 🔴 下降 ≥2\n")

    # D1 详情
    d1 = dimensions.get("eval_system", {})
    lines.append("---\n")
    lines.append("## 🔍 D1: Eval 体系详情\n")

    tc = d1.get("task_completion", {})
    lines.append("### 1.1 任务完成率\n")
    lines.append("| 指标 | 数值 |")
    lines.append("|------|------|")
    lines.append(f"| 评估方法 | {tc.get('method', 'N/A')} |")
    lines.append(f"| 总 session 数 | {tc.get('total_sessions', 'N/A')} |")
    lines.append(f"| 完成数 | {tc.get('completed', tc.get('completed_sessions', 'N/A'))} |")
    lines.append(f"| 高质量完成 | {tc.get('high_quality', 'N/A')} |")
    lines.append(f"| **完成率** | **{tc.get('completion_rate', 'N/A')}%** |")
    lines.append(f"| 评分 | {tc.get('score', 0)}/10 |")
    if tc.get("note"):
        lines.append(f"> 💡 {tc['note']}\n")

    ta = d1.get("tool_accuracy", {})
    lines.append("### 1.2 工具调用准确率\n")
    lines.append("| 指标 | 数值 |")
    lines.append("|------|------|")
    lines.append(f"| 总调用次数 | {ta.get('total_calls', ta.get('tool_mentions', 'N/A'))} |")
    lines.append(f"| 错误次数 | {ta.get('errors', 'N/A')} |")
    lines.append(f"| 准确率 | {ta.get('accuracy_rate', 'N/A')}% |")
    lines.append(f"| 评分 | {ta.get('score', 0)}/10 |")
    if ta.get("note"):
        lines.append(f"> 💡 {ta['note']}\n")

    rr = d1.get("reasoning_rounds", {})
    lines.append("### 1.3 推理效率\n")
    lines.append("| 指标 | 数值 |")
    lines.append("|------|------|")
    lines.append(f"| 平均推理轮数 | {rr.get('avg_rounds', 'N/A')} |")
    lines.append(f"| 基线轮数 | {rr.get('baseline', 'N/A')} |")
    lines.append(f"| 效率比 | {rr.get('efficiency', 'N/A')} |")
    lines.append(f"| 评分 | {rr.get('score', 0)}/10 |")

    tc2 = d1.get("token_cost", {})
    lines.append("\n### 1.4 Token 成本\n")
    lines.append("| 指标 | 数值 |")
    lines.append("|------|------|")
    total_tok = tc2.get('total_tokens', 'N/A')
    lines.append(f"| 总 Token 消耗 | {total_tok:,} |" if isinstance(total_tok, int) else f"| 总 Token 消耗 | {total_tok} |")
    avg_tok = tc2.get('avg_per_session', tc2.get('avg_per_call', 'N/A'))
    lines.append(f"| 平均每 session | {avg_tok:,} |" if isinstance(avg_tok, int) else f"| 平均每 session | {avg_tok} |")
    lines.append(f"| 成本效率 | {tc2.get('efficiency', 'N/A')} |")
    lines.append(f"| 预估成本 | ${tc2.get('estimated_cost_usd', 'N/A')} |")
    lines.append(f"| 评分 | {tc2.get('score', 0)}/10 |")

    ab = d1.get("ab_comparison", {})
    lines.append("\n### 1.5 Prompt A/B 对比\n")
    lines.append(f"- 评分：{ab.get('score', 0)}/10")
    lines.append(f"- 方法：{ab.get('method', 'N/A')}")
    if ab.get("note"):
        lines.append(f"- 💡 {ab['note']}")
    lines.append("")

    # D2 详情
    d2 = dimensions.get("tool_eval", {})
    lines.append("---\n")
    lines.append("## 🛠️ D2: Tool 评估详情\n")

    sa = d2.get("selection_accuracy", {})
    lines.append(f"### 2.1 工具选择准确率\n")
    lines.append(f"- 总调用次数：{sa.get('total_calls', 'N/A')}")
    lines.append(f"- 唯一工具数：{sa.get('unique_tools', 'N/A')}")
    lines.append(f"- 主导工具占比：{sa.get('dominant_ratio', 'N/A')}%")
    lines.append(f"- 评分：{sa.get('score', 0)}/10")
    if sa.get("issues"):
        lines.append("- 发现的问题：")
        for issue in sa["issues"][:3]:
            lines.append(f"  - {issue}")
    if sa.get("distribution"):
        lines.append("- 工具使用分布：")
        for tool, count in list(sa["distribution"].items())[:8]:
            lines.append(f"  - `{tool}`: {count} 次")
    lines.append("")

    pa = d2.get("param_accuracy", {})
    lines.append(f"### 2.2 参数传递正确率\n")
    lines.append(f"- 参数错误数：{pa.get('param_errors', 'N/A')}")
    lines.append(f"- 其他错误数：{pa.get('other_errors', 'N/A')}")
    lines.append(f"- 参数错误率：{pa.get('param_error_rate', 'N/A')}%")
    lines.append(f"- 评分：{pa.get('score', 0)}/10")
    if pa.get("error_examples"):
        lines.append("- 错误示例：")
        for ex in pa["error_examples"][:3]:
            lines.append(f"  - `{ex}`")
    lines.append("")

    ld = d2.get("loop_detection", {})
    lines.append(f"### 2.3 循环调用检测\n")
    lines.append(f"- 检测到的循环次数：{ld.get('loops_detected', 0)}")
    lines.append(f"- 最长循环链：{ld.get('max_loop_chain', 0)}")
    lines.append(f"- 评分：{ld.get('score', 0)}/10")
    lines.append("")

    es = d2.get("execution_success", {})
    lines.append(f"### 2.4 执行成功率：{es.get('success_rate', 'N/A')}%\n")
    lines.append(f"- 总调用：{es.get('total_calls', 'N/A')}")
    lines.append(f"- 成功：{es.get('success', 'N/A')}")
    lines.append(f"- 评分：{es.get('score', 0)}/10")
    lines.append("")

    # D3 详情
    d3 = dimensions.get("context_eng", {})
    lines.append("---\n")
    lines.append("## 🧠 D3: Context 工程详情\n")
    lines.append("| 子指标 | 得分 | 说明 |")
    lines.append("|--------|------|------|")

    for key, label in [("precision", "检索精确率"), ("recall", "检索召回率"),
                       ("utilization", "上下文利用率"), ("consistency", "记忆一致性")]:
        sub = d3.get(key, {})
        note = sub.get("note", sub.get("method", ""))
        lines.append(f"| {label} | {sub.get('score', 0)}/10 | {note} |")
    lines.append("")

    # D4 详情
    d4 = dimensions.get("architecture", {})
    lines.append("---\n")
    lines.append("## 🏗️ D4: 架构设计详情\n")
    lines.append("| 子指标 | 得分 | 说明 |")
    lines.append("|--------|------|------|")

    for key, label in [("decomposition", "任务分解质量"), ("orchestration", "编排合理性"),
                       ("fault_tolerance", "容错与恢复"), ("evolvability", "可进化性")]:
        sub = d4.get(key, {})
        note_parts = []
        for k, v in sub.items():
            if isinstance(v, bool) and v:
                note_parts.append(k.replace("has_", ""))
        note = ", ".join(note_parts) if note_parts else sub.get("method", "")
        lines.append(f"| {label} | {sub.get('score', 0)}/10 | {note} |")
    lines.append("")

    # D5 详情
    d5 = dimensions.get("observability", {})
    lines.append("---\n")
    lines.append("## 📡 D5: 可观测性详情\n")
    lines.append("| 子指标 | 得分 | 说明 |")
    lines.append("|--------|------|------|")

    for key, label in [("trace_completeness", "Trace 完整度"), ("log_quality", "日志质量"),
                       ("metrics_coverage", "指标覆盖率"), ("debug_speed", "故障定位速度")]:
        sub = d5.get(key, {})
        note = sub.get("note", sub.get("method", ""))
        lines.append(f"| {label} | {sub.get('score', 0)}/10 | {note} |")
    lines.append("")

    # 进化收益分析
    if previous:
        lines.append("---\n")
        lines.append("## 📈 进化收益分析\n")
        lines.append("### 效率提升\n")
        lines.append("| 指标 | 基线 | 当前 | 提升幅度 |")
        lines.append("|------|------|------|----------|")

        prev_d1 = prev_dims.get("eval_system", {})
        curr_d1 = dimensions.get("eval_system", {})

        for key, label in [
            ("token_cost", "Token 效率"),
            ("reasoning_rounds", "平均推理轮数"),
            ("task_completion", "任务完成率"),
        ]:
            prev_val = prev_d1.get(key, {}).get("score", 0)
            curr_val = curr_d1.get(key, {}).get("score", 0)
            pct = calc_pct_change(curr_val, prev_val)
            lines.append(f"| {label} | {prev_val} | {curr_val} | {pct} |")

        lines.append("\n### 稳定性提升\n")
        lines.append("| 指标 | 基线 | 当前 | 提升幅度 |")
        lines.append("|------|------|------|----------|")

        prev_d2 = prev_dims.get("tool_eval", {})
        curr_d2 = dimensions.get("tool_eval", {})

        for key, label in [
            ("execution_success", "执行成功率"),
            ("loop_detection", "循环调用"),
            ("selection_accuracy", "工具选择准确率"),
        ]:
            prev_val = prev_d2.get(key, {}).get("score", 0)
            curr_val = curr_d2.get(key, {}).get("score", 0)
            pct = calc_pct_change(curr_val, prev_val)
            lines.append(f"| {label} | {prev_val} | {curr_val} | {pct} |")
        lines.append("")

    # 优化建议
    lines.append("---\n")
    lines.append("## 🎯 下月优化建议\n")

    # 找出最弱维度
    dim_scores = {}
    for dim_key, (label, _) in dim_labels.items():
        dim_data = dimensions.get(dim_key, {})
        dim_max = dim_data.get("max_score", 1)
        dim_score = dim_data.get("total_score", 0)
        normalized = (dim_score / dim_max * 100) if dim_max > 0 else 0
        dim_scores[label] = normalized

    sorted_dims = sorted(dim_scores.items(), key=lambda x: x[1])

    lines.append("### 最高优先级（P0）\n")
    if sorted_dims:
        weakest = sorted_dims[0]
        lines.append(f"1. **{weakest[0]}** 当前得分仅 {weakest[1]:.0f}%，建议优先改进\n")

    lines.append("### 重要改进（P1）\n")
    if len(sorted_dims) > 1:
        for label, score in sorted_dims[1:3]:
            lines.append(f"- **{label}** 当前 {score:.0f}%，有提升空间")

    lines.append("\n### 可选优化（P2）\n")
    if len(sorted_dims) > 3:
        for label, score in sorted_dims[3:]:
            lines.append(f"- **{label}** 当前 {score:.0f}%，保持即可")

    # 维度均衡度
    all_normalized = list(dim_scores.values())
    if len(all_normalized) > 1:
        mean = sum(all_normalized) / len(all_normalized)
        variance = sum((x - mean) ** 2 for x in all_normalized) / len(all_normalized)
        stddev = math.sqrt(variance)
        lines.append(f"\n---\n")
        lines.append(f"## 📊 维度均衡度\n")
        lines.append(f"- 标准差：{stddev:.1f} （< 5 为健康）")
        if stddev > 5:
            lines.append(f"- ⚠️ 维度发展不均衡，建议重点关注低分维度")
        else:
            lines.append(f"- ✅ 各维度发展较均衡")

    lines.append(f"\n---\n")
    lines.append(f"> 本报告由 Hermes Agent 评估框架自动生成")
    lines.append(f"> 框架版本：1.0.0")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Hermes Agent 月度报告生成器")
    parser.add_argument("--current", required=True, help="当前月评估结果 JSON")
    parser.add_argument("--previous", default=None, help="上月评估结果 JSON")
    parser.add_argument("--output", default=None, help="输出文件路径")
    parser.add_argument("--history", default=None, help="历史报告目录（生成趋势）")

    args = parser.parse_args()

    current = load_json(args.current)
    previous = load_json(args.previous) if args.previous else None

    report = generate_report(current, previous)

    if args.output:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
        with open(args.output, "w") as f:
            f.write(report)
        print(f"✅ 报告已生成: {args.output}")
    else:
        print(report)


if __name__ == "__main__":
    main()
