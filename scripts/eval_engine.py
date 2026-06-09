#!/usr/bin/env python3
"""
Hermes Agent 综合评估引擎 — 五维评估模型 v2
从 state.db（Hermes 原生 schema）、skills 目录、config、Langfuse 环境变量中提取数据。

实际 state.db schema:
  sessions: id, title, started_at(REAL), message_count, tool_call_count,
            input_tokens, output_tokens, reasoning_tokens, estimated_cost_usd, model
  messages: id, session_id, role, content, tool_name, timestamp(REAL), token_count

用法：
  python eval_engine.py --full --profile dev --output reports/
  python eval_engine.py --dimension tool --profile dev
"""

import argparse
import json
import math
import os
import re
import sqlite3
import sys
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

# ──────────────────────────────────────────────
# 配置
# ──────────────────────────────────────────────

def _resolve_hermes_home() -> str:
    home = os.environ.get("HERMES_HOME", os.path.expanduser("~/.hermes"))
    if "/profiles/" in home:
        home = home.split("/profiles/")[0]
    return home

HERMES_HOME = _resolve_hermes_home()
PROFILES_DIR = os.path.join(HERMES_HOME, "profiles")

WEIGHTS = {
    "eval_system": 0.30,
    "tool_eval": 0.25,
    "context_eng": 0.15,
    "architecture": 0.15,
    "observability": 0.15,
}

D1W = {"task_completion": 8, "tool_accuracy": 7, "reasoning_rounds": 5, "token_cost": 5, "ab_comparison": 5}
D2W = {"selection_accuracy": 8, "param_accuracy": 6, "loop_detection": 5, "execution_success": 6}
D3W = {"precision": 4, "recall": 4, "utilization": 4, "consistency": 3}
D4W = {"decomposition": 4, "orchestration": 4, "fault_tolerance": 4, "evolvability": 3}
D5W = {"trace_completeness": 4, "log_quality": 4, "metrics_coverage": 4, "debug_speed": 3}


def get_profile_dir(profile: str) -> str:
    return os.path.join(PROFILES_DIR, profile)

def get_state_db(profile: str) -> str:
    return os.path.join(get_profile_dir(profile), "state.db")

def get_skills_dir(profile: str) -> str:
    return os.path.join(get_profile_dir(profile), "skills")

def safe_query(db_path: str, query: str, params: tuple = ()) -> list[dict]:
    if not os.path.exists(db_path):
        return []
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute(query, params).fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"  ⚠️ DB: {e}", file=sys.stderr)
        return []

def count_skills(profile: str) -> tuple[int, list[str]]:
    """返回 (技能数, 技能名列表)"""
    skills_dir = get_skills_dir(profile)
    names = []
    if not os.path.isdir(skills_dir):
        return 0, []
    for root, dirs, files in os.walk(skills_dir):
        if "SKILL.md" in files:
            rel = os.path.relpath(root, skills_dir)
            names.append(rel)
    return len(names), names

def read_skill_content(profile: str, skill_name: str) -> str:
    path = os.path.join(get_skills_dir(profile), skill_name, "SKILL.md")
    if os.path.exists(path):
        with open(path, "r") as f:
            return f.read()
    return ""

def check_langfuse_env() -> dict:
    return {
        "configured": all([os.environ.get("HERMES_LANGFUSE_PUBLIC_KEY"),
                           os.environ.get("HERMES_LANGFUSE_SECRET_KEY")]),
        "base_url": os.environ.get("HERMES_LANGFUSE_BASE_URL", ""),
    }

def days_ago_unix(days: int) -> float:
    return time.time() - days * 86400


# ──────────────────────────────────────────────
# D1: Eval 体系
# ──────────────────────────────────────────────

class EvalSystemEvaluator:
    def __init__(self, profile: str):
        self.profile = profile
        self.db = get_state_db(profile)

    def evaluate(self) -> dict:
        print("  📊 D1: 评估 Eval 体系...")
        r = {
            "task_completion": self._task_completion(),
            "tool_accuracy": self._tool_accuracy(),
            "reasoning_rounds": self._reasoning_rounds(),
            "token_cost": self._token_cost(),
            "ab_comparison": self._ab_comparison(),
        }
        total = sum(r[k]["score"] * D1W[k] / 10 for k in D1W)
        r["total_score"] = round(total, 2)
        r["max_score"] = 30
        return r

    def _task_completion(self) -> dict:
        cutoff = days_ago_unix(30)
        sessions = safe_query(self.db,
            "SELECT id, title, message_count, tool_call_count, started_at "
            "FROM sessions WHERE started_at > ? ORDER BY started_at DESC",
            (cutoff,))
        if not sessions:
            return {"score": 5, "method": "default", "note": "无 session 数据"}

        total = len(sessions)
        # 完成标准：消息数 >= 2（有用户输入和助手回复）
        completed = sum(1 for s in sessions if (s.get("message_count") or 0) >= 2)
        # 高质量完成：有标题 + 消息数 >= 3
        high_quality = sum(1 for s in sessions
                           if s.get("title") and s["title"] != "New Session"
                           and (s.get("message_count") or 0) >= 3)

        rate = completed / total * 100 if total else 0
        hq_rate = high_quality / total * 100 if total else 0

        # 评分：完成率为主，高质量完成为加分
        score = min(10, max(1, round(rate / 10)))
        if hq_rate > 50:
            score = min(10, score + 1)

        return {
            "score": score,
            "total_sessions": total,
            "completed": completed,
            "high_quality": high_quality,
            "completion_rate": round(rate, 1),
            "high_quality_rate": round(hq_rate, 1),
            "method": "session_analysis",
        }

    def _tool_accuracy(self) -> dict:
        cutoff = days_ago_unix(30)
        # 从 messages 中获取工具调用记录
        tool_msgs = safe_query(self.db,
            "SELECT tool_name, content FROM messages "
            "WHERE role = 'tool' AND tool_name IS NOT NULL AND timestamp > ?",
            (cutoff,))

        if not tool_msgs:
            return {"score": 5, "method": "default", "note": "无工具调用数据"}

        total = len(tool_msgs)
        # 检测错误：仅检测真正的错误信号，排除 "success": true 等正常响应
        errors = 0
        error_examples = []
        for m in tool_msgs:
            content = m.get("content", "") or ""
            cl = content.lower()
            # 精确错误检测：exit_code 非 0、明确的 error 字段、traceback
            is_error = False
            if '"exit_code": 1' in content or '"exit_code": 127' in content:
                is_error = True
            elif '"error"' in content and '"success": true' not in content:
                is_error = True
            elif 'traceback (most recent call' in cl:
                is_error = True
            elif '"success": false' in content:
                is_error = True
            if is_error:
                errors += 1
                if len(error_examples) < 3:
                    error_examples.append(f"{m['tool_name']}: {content[:80]}")

        accuracy = (1 - errors / total) * 100 if total else 100
        score = min(10, max(1, round(accuracy / 10)))

        return {
            "score": score,
            "total_calls": total,
            "errors": errors,
            "accuracy_rate": round(accuracy, 1),
            "error_examples": error_examples,
            "method": "content_analysis",
        }

    def _reasoning_rounds(self) -> dict:
        cutoff = days_ago_unix(30)
        sessions = safe_query(self.db,
            "SELECT message_count, tool_call_count FROM sessions WHERE started_at > ?",
            (cutoff,))
        if not sessions:
            return {"score": 5, "method": "default", "note": "无数据"}

        msg_counts = [s["message_count"] or 0 for s in sessions]
        avg = sum(msg_counts) / len(msg_counts) if msg_counts else 0

        # 基线：平均每 session 15 轮消息（多轮对话正常）
        efficiency = 15 / avg if avg > 0 else 1
        score = min(10, max(1, round(efficiency * 7)))

        return {
            "score": score,
            "avg_messages": round(avg, 1),
            "baseline": 5,
            "efficiency": round(min(efficiency, 2), 2),
            "session_count": len(sessions),
            "method": "session_analysis",
        }

    def _token_cost(self) -> dict:
        cutoff = days_ago_unix(30)
        data = safe_query(self.db,
            "SELECT SUM(input_tokens) as ti, SUM(output_tokens) as to2, "
            "SUM(reasoning_tokens) as tr, COUNT(*) as n, "
            "SUM(estimated_cost_usd) as cost "
            "FROM sessions WHERE started_at > ?",
            (cutoff,))

        if not data or not data[0].get("n"):
            return {"score": 5, "method": "default", "note": "无 token 数据"}

        d = data[0]
        total_in = d["ti"] or 0
        total_out = d["to2"] or 0
        total_reasoning = d["tr"] or 0
        total_tokens = total_in + total_out + total_reasoning
        n = d["n"]
        avg = total_tokens / n if n else 0
        cost = d["cost"] or 0

        # 基线：每 session 20000 tokens（含工具调用的多轮对话）
        efficiency = 20000 / avg if avg > 0 else 1
        score = min(10, max(1, round(efficiency * 7)))

        return {
            "score": score,
            "total_tokens": total_tokens,
            "total_input": total_in,
            "total_output": total_out,
            "total_reasoning": total_reasoning,
            "avg_per_session": round(avg),
            "estimated_cost_usd": round(cost, 4),
            "session_count": n,
            "efficiency": round(min(efficiency, 2), 2),
            "method": "token_analysis",
        }

    def _ab_comparison(self) -> dict:
        profile_dir = get_profile_dir(self.profile)
        has_darwin = os.path.isdir(os.path.join(get_skills_dir(self.profile), "darwin-skill"))
        has_ralph = os.path.isdir(os.path.join(get_skills_dir(self.profile), "ralph-self-evolve"))
        has_eval_reports = os.path.isdir(os.path.join(profile_dir, "eval_reports"))

        score = 3
        if has_darwin: score += 3
        if has_ralph: score += 2
        if has_eval_reports: score += 1

        return {
            "score": min(10, score),
            "has_darwin": has_darwin,
            "has_ralph": has_ralph,
            "has_eval_reports": has_eval_reports,
            "method": "capability_assessment",
        }


# ──────────────────────────────────────────────
# D2: Tool 评估
# ──────────────────────────────────────────────

class ToolEvaluator:
    def __init__(self, profile: str):
        self.profile = profile
        self.db = get_state_db(profile)

    def evaluate(self) -> dict:
        print("  🛠️ D2: 评估 Tool 使用...")
        r = {
            "selection_accuracy": self._selection(),
            "param_accuracy": self._params(),
            "loop_detection": self._loops(),
            "execution_success": self._execution(),
        }
        total = sum(r[k]["score"] * D2W[k] / 10 for k in D2W)
        r["total_score"] = round(total, 2)
        r["max_score"] = 25
        return r

    def _selection(self) -> dict:
        cutoff = days_ago_unix(30)
        tools = safe_query(self.db,
            "SELECT tool_name, COUNT(*) as cnt FROM messages "
            "WHERE role = 'tool' AND tool_name IS NOT NULL AND timestamp > ? "
            "GROUP BY tool_name ORDER BY cnt DESC",
            (cutoff,))

        if not tools:
            return {"score": 5, "method": "default", "note": "无工具调用数据"}

        total = sum(t["cnt"] for t in tools)
        distribution = {t["tool_name"]: t["cnt"] for t in tools}
        diversity = len(distribution)

        # 评估：工具多样性 + 没有单一工具占比过高
        max_ratio = max(t["cnt"] for t in tools) / total if total else 0
        issues = []
        if max_ratio > 0.6:
            dominant = tools[0]["tool_name"]
            issues.append(f"{dominant} 占比 {max_ratio*100:.0f}%，可能过度依赖")

        score = min(10, max(3, diversity))
        if max_ratio > 0.7:
            score = max(1, score - 2)

        return {
            "score": score,
            "total_calls": total,
            "unique_tools": diversity,
            "distribution": distribution,
            "dominant_ratio": round(max_ratio * 100, 1),
            "issues": issues,
            "method": "usage_analysis",
        }

    def _params(self) -> dict:
        # 分析 tool_calls JSON 中的参数质量
        cutoff = days_ago_unix(30)
        tool_calls = safe_query(self.db,
            "SELECT tool_name, tool_calls, content FROM messages "
            "WHERE role = 'assistant' AND tool_calls IS NOT NULL AND timestamp > ?",
            (cutoff,))

        if not tool_calls:
            return {"score": 7, "method": "default", "note": "无工具调用 JSON 数据"}

        total_params = 0
        issues = 0
        for tc in tool_calls:
            try:
                calls = json.loads(tc["tool_calls"]) if tc["tool_calls"] else []
                for call in calls:
                    args = call.get("arguments", call.get("args", {}))
                    if isinstance(args, dict):
                        total_params += len(args)
                        # 检测空参数
                        for k, v in args.items():
                            if v is None or v == "":
                                issues += 1
            except (json.JSONDecodeError, TypeError):
                issues += 1

        error_rate = issues / max(total_params, 1)
        score = max(1, round(10 * (1 - error_rate)))

        return {
            "score": min(10, score),
            "total_params": total_params,
            "issues": issues,
            "error_rate": round(error_rate * 100, 1),
            "method": "param_analysis",
        }

    def _loops(self) -> dict:
        cutoff = days_ago_unix(30)
        # 获取所有工具调用按 session 和时间排序
        calls = safe_query(self.db,
            "SELECT session_id, tool_name, timestamp FROM messages "
            "WHERE role = 'tool' AND tool_name IS NOT NULL AND timestamp > ? "
            "ORDER BY session_id, timestamp",
            (cutoff,))

        if not calls:
            return {"score": 8, "method": "default", "note": "无数据"}

        # 检测循环：同一 session 中连续相同工具调用
        loops = []
        prev_session = None
        prev_tool = None
        repeat = 0

        for c in calls:
            sid, tool = c["session_id"], c["tool_name"]
            if sid != prev_session:
                if repeat >= 3:
                    loops.append({"session": prev_session, "tool": prev_tool, "count": repeat})
                prev_session, prev_tool, repeat = sid, tool, 1
            elif tool == prev_tool:
                repeat += 1
            else:
                if repeat >= 3:
                    loops.append({"session": prev_session, "tool": prev_tool, "count": repeat})
                prev_tool, repeat = tool, 1

        if repeat >= 3:
            loops.append({"session": prev_session, "tool": prev_tool, "count": repeat})

        # 也检测总调用次数过多的 session
        session_counts = Counter(c["session_id"] for c in calls)
        heavy_sessions = [(sid, cnt) for sid, cnt in session_counts.items() if cnt > 20]

        score = max(0, 10 - len(loops) * 2 - len(heavy_sessions))

        return {
            "score": min(10, score),
            "loops_detected": len(loops),
            "loop_details": loops[:5],
            "heavy_sessions": len(heavy_sessions),
            "max_loop_chain": max((l["count"] for l in loops), default=0),
            "method": "pattern_detection",
        }

    def _execution(self) -> dict:
        cutoff = days_ago_unix(30)
        tools = safe_query(self.db,
            "SELECT content FROM messages "
            "WHERE role = 'tool' AND tool_name IS NOT NULL AND timestamp > ?",
            (cutoff,))

        if not tools:
            return {"score": 7, "method": "default", "note": "无数据"}

        total = len(tools)
        success = 0
        for t in tools:
            content = t.get("content", "") or ""
            cl = content.lower()
            # 成功标志：有实际内容
            if content and len(content) > 10:
                # 明确失败信号
                is_fail = False
                if '"exit_code": 1' in content and '"success": true' not in content:
                    is_fail = True
                elif '"success": false' in content:
                    is_fail = True
                elif 'traceback (most recent call' in cl:
                    is_fail = True
                if not is_fail:
                    success += 1

        rate = success / total * 100 if total else 0
        score = min(10, max(1, round(rate / 10)))

        return {
            "score": score,
            "total_calls": total,
            "success": success,
            "success_rate": round(rate, 1),
            "method": "content_analysis",
        }


# ──────────────────────────────────────────────
# D3: Context 工程
# ──────────────────────────────────────────────

class ContextEngineerEvaluator:
    def __init__(self, profile: str):
        self.profile = profile
        self.db = get_state_db(profile)

    def evaluate(self) -> dict:
        print("  🧠 D3: 评估 Context 工程...")
        r = {
            "precision": self._precision(),
            "recall": self._recall(),
            "utilization": self._utilization(),
            "consistency": self._consistency(),
        }
        total = sum(r[k]["score"] * D3W[k] / 10 for k in D3W)
        r["total_score"] = round(total, 2)
        r["max_score"] = 15
        return r

    def _precision(self) -> dict:
        # 检查 memory 系统使用
        memory_dir = os.path.join(get_profile_dir(self.profile), "memories")
        memory_files = []
        if os.path.isdir(memory_dir):
            memory_files = [f for f in os.listdir(memory_dir) if not f.startswith(".")]

        # 检查 session 中的搜索工具使用
        cutoff = days_ago_unix(30)
        search_calls = safe_query(self.db,
            "SELECT COUNT(*) as n FROM messages "
            "WHERE tool_name IN ('session_search','search_files','web_search') AND timestamp > ?",
            (cutoff,))
        search_n = search_calls[0]["n"] if search_calls else 0

        score = 3
        if memory_files: score += 2
        if len(memory_files) > 3: score += 1
        if search_n > 5: score += 2
        if search_n > 20: score += 1

        return {"score": min(10, score), "memory_files": len(memory_files),
                "search_calls": search_n, "method": "infrastructure_analysis"}

    def _recall(self) -> dict:
        skill_count, _ = count_skills(self.profile)
        memory_dir = os.path.join(get_profile_dir(self.profile), "memories")
        mem_size = 0
        if os.path.isdir(memory_dir):
            for f in os.listdir(memory_dir):
                fp = os.path.join(memory_dir, f)
                if os.path.isfile(fp): mem_size += os.path.getsize(fp)

        score = 3
        if mem_size > 500: score += 2
        if skill_count > 10: score += 2
        if skill_count > 30: score += 2

        return {"score": min(10, score), "memory_bytes": mem_size,
                "skill_count": skill_count, "method": "coverage_analysis"}

    def _utilization(self) -> dict:
        profile_dir = get_profile_dir(self.profile)
        ctx_files = []
        for name in ["SOUL.md"]:
            fp = os.path.join(profile_dir, name)
            if os.path.exists(fp):
                ctx_files.append({"name": name, "size": os.path.getsize(fp)})

        has_memory = os.path.isdir(os.path.join(profile_dir, "memories"))

        score = 2
        for cf in ctx_files:
            if cf["size"] > 100: score += 2
        if has_memory: score += 2
        if len(ctx_files) >= 1: score += 1

        return {"score": min(10, score), "context_files": ctx_files,
                "has_memory": has_memory, "method": "context_analysis"}

    def _consistency(self) -> dict:
        # 检查记忆文件是否存在和有内容
        memory_dir = os.path.join(get_profile_dir(self.profile), "memories")
        if not os.path.isdir(memory_dir):
            return {"score": 5, "method": "default", "note": "无记忆目录"}

        files = [f for f in os.listdir(memory_dir) if not f.startswith(".")]
        total_size = 0
        for f in files:
            fp = os.path.join(memory_dir, f)
            if os.path.isfile(fp):
                total_size += os.path.getsize(fp)

        score = 5
        if files: score += 2
        if total_size > 2000: score += 1

        return {"score": min(10, score), "memory_files": len(files),
                "total_size": total_size, "method": "consistency_check"}


# ──────────────────────────────────────────────
# D4: 架构设计
# ──────────────────────────────────────────────

class ArchitectureEvaluator:
    def __init__(self, profile: str):
        self.profile = profile

    def evaluate(self) -> dict:
        print("  🏗️ D4: 评估架构设计...")
        r = {
            "decomposition": self._decomposition(),
            "orchestration": self._orchestration(),
            "fault_tolerance": self._fault_tolerance(),
            "evolvability": self._evolvability(),
        }
        total = sum(r[k]["score"] * D4W[k] / 10 for k in D4W)
        r["total_score"] = round(total, 2)
        r["max_score"] = 15
        return r

    def _scan_skills(self) -> tuple[int, int, int, int]:
        """扫描所有 skills，返回 (总数, 步骤数, 错误处理数, 检查点数)"""
        skills_dir = get_skills_dir(self.profile)
        total = steps = errors = checkpoints = 0
        if not os.path.isdir(skills_dir):
            return 0, 0, 0, 0
        for root, dirs, files in os.walk(skills_dir):
            if "SKILL.md" in files:
                total += 1
                try:
                    with open(os.path.join(root, "SKILL.md")) as f:
                        content = f.read()
                    steps += len(re.findall(r'Step \d|Phase \d|### \d', content))
                    errors += len(re.findall(r'error|失败|fallback|重试|retry|recover|恢复|降级|兜底', content, re.I))
                    checkpoints += len(re.findall(r'CHECKPOINT|检查点|🛑|🔴|STOP', content))
                except Exception:
                    pass
        return total, steps, errors, checkpoints

    def _decomposition(self) -> dict:
        total, steps, _, _ = self._scan_skills()
        avg = steps / total if total else 0
        score = 2
        if avg > 2: score += 2
        if avg > 5: score += 2
        if total > 10: score += 1
        return {"score": min(10, score), "skills": total, "avg_steps": round(avg, 1),
                "method": "structure_analysis"}

    def _orchestration(self) -> dict:
        skills_dir = get_skills_dir(self.profile)
        has = {"delegate": False, "execute_code": False, "cron": False, "parallel": False}
        if os.path.isdir(skills_dir):
            for root, dirs, files in os.walk(skills_dir):
                if "SKILL.md" in files:
                    try:
                        with open(os.path.join(root, "SKILL.md")) as f:
                            c = f.read().lower()
                        if "delegate" in c or "并行" in c: has["delegate"] = True
                        if "execute_code" in c: has["execute_code"] = True
                        if "cron" in c: has["cron"] = True
                        if "parallel" in c: has["parallel"] = True
                    except Exception:
                        pass
        score = 3 + sum(2 for v in has.values() if v)
        return {"score": min(10, score), **{f"has_{k}": v for k, v in has.items()},
                "method": "capability_check"}

    def _fault_tolerance(self) -> dict:
        _, _, errors, checkpoints = self._scan_skills()
        score = 2
        if errors > 5: score += 2
        if errors > 15: score += 1
        if checkpoints > 3: score += 2
        if checkpoints > 10: score += 1
        return {"score": min(10, score), "error_handling": errors,
                "checkpoints": checkpoints, "method": "resilience_analysis"}

    def _evolvability(self) -> dict:
        sdir = get_skills_dir(self.profile)
        has = {}
        for name in ["darwin-skill", "ralph-self-evolve", "capability-evolver", "self-evolution-system"]:
            has[name] = os.path.isdir(os.path.join(sdir, name))
        has["evolution_log"] = os.path.isdir(os.path.join(get_profile_dir(self.profile), "evolution"))
        score = 2 + sum(2 for v in has.values() if v)
        return {"score": min(10, score), **{f"has_{k}": v for k, v in has.items()},
                "method": "evolution_capability"}


# ──────────────────────────────────────────────
# D5: 可观测性
# ──────────────────────────────────────────────

class ObservabilityEvaluator:
    def __init__(self, profile: str):
        self.profile = profile
        self.db = get_state_db(profile)

    def evaluate(self) -> dict:
        print("  📡 D5: 评估可观测性...")
        r = {
            "trace_completeness": self._traces(),
            "log_quality": self._logs(),
            "metrics_coverage": self._metrics(),
            "debug_speed": self._debug(),
        }
        total = sum(r[k]["score"] * D5W[k] / 10 for k in D5W)
        r["total_score"] = round(total, 2)
        r["max_score"] = 15
        return r

    def _traces(self) -> dict:
        langfuse = check_langfuse_env()
        score = 2
        if langfuse["configured"]: score += 4
        if langfuse["base_url"]: score += 1
        # 检查 plugin
        plugins_dir = os.path.join(get_profile_dir(self.profile), "plugins")
        has_plugin = False
        if os.path.isdir(plugins_dir):
            for r, d, f in os.walk(plugins_dir):
                if "langfuse" in r.lower(): has_plugin = True
        if has_plugin: score += 2
        return {"score": min(10, score), "langfuse": langfuse["configured"],
                "has_plugin": has_plugin, "method": "config_check"}

    def _logs(self) -> dict:
        # state.db 本身就是最好的日志
        msg_count = safe_query(self.db, "SELECT COUNT(*) as n FROM messages")
        n = msg_count[0]["n"] if msg_count else 0
        # 检查 session 统计
        session_stats = safe_query(self.db,
            "SELECT COUNT(*) as n, SUM(tool_call_count) as tc FROM sessions")
        sessions_n = session_stats[0]["n"] if session_stats else 0
        tool_calls = session_stats[0]["tc"] if session_stats else 0

        score = 2
        if n > 50: score += 2
        if n > 500: score += 1
        if sessions_n > 10: score += 2
        if tool_calls > 20: score += 1

        return {"score": min(10, score), "messages": n, "sessions": sessions_n,
                "tool_calls_total": tool_calls, "method": "db_analysis"}

    def _metrics(self) -> dict:
        langfuse = check_langfuse_env()
        # 检查 state.db 中是否有 token/cost 数据
        has_token_data = safe_query(self.db,
            "SELECT COUNT(*) as n FROM sessions WHERE input_tokens > 0")
        has_tokens = (has_token_data[0]["n"] if has_token_data else 0) > 0

        score = 2
        if has_tokens: score += 3
        if langfuse["configured"]: score += 3

        return {"score": min(10, score), "has_token_metrics": has_tokens,
                "langfuse_metrics": langfuse["configured"], "method": "coverage_check"}

    def _debug(self) -> dict:
        # session_search 是内置的调试能力
        skill_count, _ = count_skills(self.profile)
        has_debug_skills = False
        sdir = get_skills_dir(self.profile)
        if os.path.isdir(sdir):
            for root, dirs, files in os.walk(sdir):
                if "SKILL.md" in files:
                    try:
                        with open(os.path.join(root, "SKILL.md")) as f:
                            if any(kw in f.read().lower() for kw in ["debug", "排障", "troubleshoot"]):
                                has_debug_skills = True
                    except Exception:
                        pass

        score = 5  # session_search 基础分
        if has_debug_skills: score += 2
        if skill_count > 20: score += 1

        return {"score": min(10, score), "has_session_search": True,
                "has_debug_skills": has_debug_skills, "method": "capability_assessment"}


# ──────────────────────────────────────────────
# 主引擎
# ──────────────────────────────────────────────

class EvalEngine:
    def __init__(self, profile: str, output_dir: str = None):
        self.profile = profile
        self.output_dir = output_dir or os.path.join(get_profile_dir(profile), "eval_reports")
        os.makedirs(self.output_dir, exist_ok=True)

    def run_full(self, quiet: bool = False) -> dict:
        if not quiet:
            print(f"\n{'='*60}")
            print(f"  Hermes Agent 综合评估 — Profile: {self.profile}")
            print(f"  时间: {datetime.now().isoformat()}")
            print(f"{'='*60}\n")

        results = {
            "metadata": {
                "profile": self.profile,
                "timestamp": datetime.now().isoformat(),
                "eval_mode": "full",
                "framework_version": "2.0.0",
            },
            "dimensions": {},
        }

        evaluators = {
            "eval_system": EvalSystemEvaluator(self.profile),
            "tool_eval": ToolEvaluator(self.profile),
            "context_eng": ContextEngineerEvaluator(self.profile),
            "architecture": ArchitectureEvaluator(self.profile),
            "observability": ObservabilityEvaluator(self.profile),
        }

        for name, ev in evaluators.items():
            try:
                results["dimensions"][name] = ev.evaluate()
            except Exception as e:
                print(f"  ❌ {name}: {e}", file=sys.stderr)
                results["dimensions"][name] = {"total_score": 0, "max_score": int(WEIGHTS[name]*100), "error": str(e)}

        total = 0
        for dim, w in WEIGHTS.items():
            ds = results["dimensions"].get(dim, {})
            dm = ds.get("max_score", 1)
            total += (ds.get("total_score", 0) / dm * 100 * w) if dm else 0

        results["summary"] = {
            "total_score": round(total, 1),
            "max_score": 100,
            "dimension_scores": {
                dim: {
                    "score": results["dimensions"][dim].get("total_score", 0),
                    "max": results["dimensions"][dim].get("max_score", 0),
                    "normalized": round(
                        results["dimensions"][dim].get("total_score", 0)
                        / max(results["dimensions"][dim].get("max_score", 1), 1) * 100, 1),
                }
                for dim in WEIGHTS
            },
        }

        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        out = os.path.join(self.output_dir, f"eval-{ts}.json")
        with open(out, "w") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        results["_output_file"] = out
        return results

    def run_dimension(self, dimension: str) -> dict:
        map_ = {
            "eval": ("eval_system", EvalSystemEvaluator),
            "tool": ("tool_eval", ToolEvaluator),
            "context": ("context_eng", ContextEngineerEvaluator),
            "architecture": ("architecture", ArchitectureEvaluator),
            "observability": ("observability", ObservabilityEvaluator),
            "obs": ("observability", ObservabilityEvaluator),
        }
        if dimension not in map_:
            print(f"❌ 未知维度: {dimension}，可选: {', '.join(map_.keys())}")
            sys.exit(1)
        key, cls = map_[dimension]
        r = cls(self.profile).evaluate()
        r["dimension"] = key
        return r


def print_results(results: dict, quiet: bool = False):
    if quiet:
        return
    s = results.get("summary", {})
    print(f"\n{'='*60}")
    print(f"  评估结果摘要")
    print(f"{'='*60}")
    print(f"\n  📊 综合评分: {s.get('total_score', 0)} / 100\n")

    labels = {
        "eval_system": "D1: Eval 体系  ",
        "tool_eval": "D2: Tool 评估  ",
        "context_eng": "D3: Context 工程",
        "architecture": "D4: 架构设计    ",
        "observability": "D5: 可观测性    ",
    }
    for dim, label in labels.items():
        info = s.get("dimension_scores", {}).get(dim, {})
        sc, mx, nm = info.get("score", 0), info.get("max", 0), info.get("normalized", 0)
        bar = "█" * int(nm / 5) + "░" * (20 - int(nm / 5))
        print(f"  {label} {sc:5.1f}/{mx}  {bar}  {nm:.0f}%")

    print(f"\n{'='*60}")
    if "_output_file" in results:
        print(f"\n  📁 详细结果: {results['_output_file']}")


def main():
    p = argparse.ArgumentParser(description="Hermes Agent 综合评估引擎 v2")
    p.add_argument("--profile", default="dev")
    p.add_argument("--output", default=None)
    p.add_argument("--full", action="store_true")
    p.add_argument("--dimension", choices=["eval", "tool", "context", "architecture", "observability", "obs"])
    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    if not args.full and not args.dimension:
        p.error("必须指定 --full 或 --dimension <name>")

    engine = EvalEngine(args.profile, args.output)
    if args.json:
        # Redirect progress messages to stderr when outputting JSON
        old_stdout = sys.stdout
        sys.stdout = sys.stderr
        if args.full:
            r = engine.run_full()
        else:
            r = engine.run_dimension(args.dimension)
        sys.stdout = old_stdout
        print(json.dumps(r, indent=2, ensure_ascii=False))
    elif args.full:
        r = engine.run_full()
        print_results(r)
    else:
        r = engine.run_dimension(args.dimension)
        print(json.dumps(r, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
