#!/usr/bin/env python3
"""
Hermes Agent 月度自检进化集成脚本

集成 RALPH 进化循环 + 五维评估框架，用于月度自动化自检。

用法：
  # 月度自检（完整流程）
  python monthly_eval.py --profile dev --full

  # 快速检查（只运行评分，不触发进化）
  python monthly_eval.py --profile dev --check-only

  # 对比两个月的评估结果
  python monthly_eval.py --profile dev --compare eval-202605.json eval-202606.json

  # 生成 A/B 对比报告
  python monthly_eval.py --profile dev --ab-test prompt_a.md prompt_b.md
"""

import argparse
import glob
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
SKILL_DIR = SCRIPT_DIR.parent
def _resolve_hermes_home() -> str:
    home = os.environ.get("HERMES_HOME", os.path.expanduser("~/.hermes"))
    if "/profiles/" in home:
        home = home.split("/profiles/")[0]
    return home

HERMES_HOME = _resolve_hermes_home()


def get_reports_dir(profile: str) -> str:
    reports_dir = os.path.join(HERMES_HOME, "profiles", profile, "eval_reports")
    os.makedirs(reports_dir, exist_ok=True)
    os.makedirs(os.path.join(reports_dir, "monthly"), exist_ok=True)
    return reports_dir


def get_latest_eval(profile: str) -> dict | None:
    """获取最近一次评估结果"""
    reports_dir = get_reports_dir(profile)
    files = sorted(glob.glob(os.path.join(reports_dir, "eval-*.json")))
    if not files:
        return None
    with open(files[-1], "r") as f:
        return json.load(f)


def run_eval(profile: str, dimension: str = None) -> dict:
    """运行评估"""
    cmd = [sys.executable, str(SCRIPT_DIR / "eval_engine.py"), "--profile", profile, "--json"]
    if dimension:
        cmd.extend(["--dimension", dimension])
    else:
        cmd.append("--full")

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"❌ 评估失败: {result.stderr}", file=sys.stderr)
        return {}

    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        print(f"❌ 评估输出非 JSON: {result.stdout[:200]}", file=sys.stderr)
        return {}


def generate_report(current_path: str, previous_path: str = None, output_path: str = None) -> str:
    """生成报告"""
    cmd = [sys.executable, str(SCRIPT_DIR / "report_generator.py"), "--current", current_path]
    if previous_path:
        cmd.extend(["--previous", previous_path])
    if output_path:
        cmd.extend(["--output", output_path])

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"❌ 报告生成失败: {result.stderr}", file=sys.stderr)
        return ""

    return result.stdout


def save_eval_result(profile: str, results: dict) -> str:
    """保存评估结果"""
    reports_dir = get_reports_dir(profile)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    filename = f"eval-{timestamp}.json"
    filepath = os.path.join(reports_dir, filename)

    with open(filepath, "w") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    return filepath


def compare_evals(current: dict, previous: dict) -> dict:
    """对比两次评估结果"""
    curr_score = current.get("summary", {}).get("total_score", 0)
    prev_score = previous.get("summary", {}).get("total_score", 0)
    delta = curr_score - prev_score

    # 维度对比
    dim_comparison = {}
    for dim in ["eval_system", "tool_eval", "context_eng", "architecture", "observability"]:
        curr_dim = current.get("dimensions", {}).get(dim, {}).get("total_score", 0)
        prev_dim = previous.get("dimensions", {}).get(dim, {}).get("total_score", 0)
        dim_comparison[dim] = {
            "current": curr_dim,
            "previous": prev_dim,
            "delta": curr_dim - prev_dim,
        }

    return {
        "current_score": curr_score,
        "previous_score": prev_score,
        "delta": delta,
        "improved": delta > 0,
        "dimension_comparison": dim_comparison,
        "recommendation": "保留改进" if delta > 0 else "建议回滚" if delta < -2 else "持平，观察",
    }


def run_full_monthly(profile: str) -> dict:
    """运行完整月度自检"""
    print(f"\n{'='*60}")
    print(f"  🔄 月度自检进化 — {datetime.now().strftime('%Y-%m-%d')}")
    print(f"  Profile: {profile}")
    print(f"{'='*60}\n")

    # Step 1: 获取上月基线
    print("📋 Step 1: 加载上月基线...")
    previous = get_latest_eval(profile)
    if previous:
        prev_score = previous.get("summary", {}).get("total_score", 0)
        print(f"   上月综合评分: {prev_score}")
    else:
        print("   ⚠️ 无历史数据，本次为首次评估")

    # Step 2: 运行完整评估
    print("\n📊 Step 2: 运行五维评估...")
    current = run_eval(profile)
    if not current:
        print("   ❌ 评估失败，终止")
        return {}

    curr_score = current.get("summary", {}).get("total_score", 0)
    print(f"   本月综合评分: {curr_score}")

    # Step 3: 保存结果
    print("\n💾 Step 3: 保存评估结果...")
    filepath = save_eval_result(profile, current)
    print(f"   已保存: {filepath}")

    # Step 4: 对比分析
    if previous:
        print("\n📈 Step 4: 对比分析...")
        comparison = compare_evals(current, previous)
        delta = comparison["delta"]
        print(f"   变化: {'+' if delta > 0 else ''}{delta:.1f} 分")
        print(f"   建议: {comparison['recommendation']}")

        # 保存对比结果
        comparison_path = filepath.replace("eval-", "comparison-")
        with open(comparison_path, "w") as f:
            json.dump(comparison, f, indent=2, ensure_ascii=False)
        print(f"   对比结果: {comparison_path}")
    else:
        comparison = None

    # Step 5: 生成报告
    print("\n📝 Step 5: 生成月度报告...")
    report_dir = os.path.join(get_reports_dir(profile), "monthly")
    os.makedirs(report_dir, exist_ok=True)
    report_path = os.path.join(report_dir, f"report-{datetime.now().strftime('%Y%m')}.md")

    prev_path = None
    if previous:
        # 找到上月评估文件
        reports_dir = get_reports_dir(profile)
        files = sorted(glob.glob(os.path.join(reports_dir, "eval-*.json")))
        if len(files) >= 2:
            prev_path = files[-2]

    report = generate_report(filepath, prev_path, report_path)
    if report_path and os.path.exists(report_path):
        print(f"   报告已生成: {report_path}")

    # Step 6: 汇总
    print(f"\n{'='*60}")
    print(f"  ✅ 月度自检完成")
    print(f"{'='*60}")
    print(f"  综合评分: {curr_score}/100")
    if comparison:
        print(f"  进化收益: {'+' if comparison['delta'] > 0 else ''}{comparison['delta']:.1f}")
    print(f"  评估文件: {filepath}")
    if os.path.exists(report_path):
        print(f"  月度报告: {report_path}")
    print(f"{'='*60}\n")

    return {
        "current": current,
        "previous": previous,
        "comparison": comparison,
        "files": {
            "eval": filepath,
            "report": report_path if os.path.exists(report_path) else None,
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Hermes Agent 月度自检进化")
    parser.add_argument("--profile", default="dev", help="Hermes profile")
    parser.add_argument("--full", action="store_true", help="完整月度自检")
    parser.add_argument("--check-only", action="store_true", help="只运行评分")
    parser.add_argument("--compare", nargs=2, help="对比两次评估结果")
    parser.add_argument("--ab-test", nargs=2, help="A/B 测试对比")

    args = parser.parse_args()

    if args.full:
        result = run_full_monthly(args.profile)
    elif args.check_only:
        result = run_eval(args.profile)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.compare:
        current = load_json(args.compare[1])
        previous = load_json(args.compare[0])
        comparison = compare_evals(current, previous)
        print(json.dumps(comparison, indent=2, ensure_ascii=False))
    else:
        parser.error("必须指定 --full、--check-only 或 --compare")


def load_json(path: str) -> dict:
    with open(path, "r") as f:
        return json.load(f)


if __name__ == "__main__":
    main()
