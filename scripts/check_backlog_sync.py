#!/usr/bin/env python3
"""Validate backlog/BACKLOG.json schema, acyclic dependencies, and parity with BACKLOG.md."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKLOG_JSON = ROOT / "backlog" / "BACKLOG.json"
BACKLOG_MD = ROOT / "backlog" / "BACKLOG.md"

REQUIRED_FIELDS = {
    "id",
    "title",
    "scope",
    "dependencies",
    "risk",
    "acceptance_criteria",
    "test_command",
    "recommended_model_tier",
    "observed_model_usage",
    "status",
    "issue_ref",
    "pr_ref",
}
VALID_RISKS = {"low", "medium", "high"}
VALID_STATUSES = {"pending", "in_progress", "blocked", "done"}
VALID_TIERS = {"cheap", "standard", "reasoning"}


def check_acyclic(graph: dict[str, list[str]]) -> list[str]:
    visiting: set[str] = set()
    visited: set[str] = set()
    errors: list[str] = []

    def dfs(node: str) -> None:
        if node in visiting:
            errors.append(f"Cycle detected involving task {node}")
            return
        if node in visited:
            return
        visiting.add(node)
        for dep in graph.get(node, []):
            if dep not in graph:
                errors.append(f"Task {node} references unknown dependency {dep}")
            else:
                dfs(dep)
        visiting.remove(node)
        visited.add(node)

    for task_id in graph:
        dfs(task_id)
    return errors


def main() -> int:
    errors: list[str] = []
    if not BACKLOG_JSON.exists() or not BACKLOG_MD.exists():
        print("Missing backlog/BACKLOG.json or backlog/BACKLOG.md", file=sys.stderr)
        return 1

    data = json.loads(BACKLOG_JSON.read_text(encoding="utf-8"))
    tasks = data.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        print("BACKLOG.json must contain a non-empty 'tasks' list", file=sys.stderr)
        return 1

    md_text = BACKLOG_MD.read_text(encoding="utf-8")
    graph: dict[str, list[str]] = {}
    seen_ids: set[str] = set()

    for task in tasks:
        missing = REQUIRED_FIELDS - set(task.keys())
        tid = str(task.get("id", "<missing>"))
        if missing:
            errors.append(f"Task {tid} missing fields: {sorted(missing)}")
            continue
        if tid in seen_ids:
            errors.append(f"Duplicate task id: {tid}")
        seen_ids.add(tid)
        if task["risk"] not in VALID_RISKS:
            errors.append(f"Task {tid} invalid risk: {task['risk']}")
        if task["status"] not in VALID_STATUSES:
            errors.append(f"Task {tid} invalid status: {task['status']}")
        if task["recommended_model_tier"] not in VALID_TIERS:
            errors.append(
                f"Task {tid} invalid recommended_model_tier: {task['recommended_model_tier']}"
            )
        if not task["acceptance_criteria"]:
            errors.append(f"Task {tid} must have non-empty acceptance_criteria")
        deps = task["dependencies"]
        if not isinstance(deps, list):
            errors.append(f"Task {tid} dependencies must be a list")
            continue
        graph[tid] = deps
        if f"| {tid} |" not in md_text:
            errors.append(f"Task {tid} missing from backlog/BACKLOG.md table")
        if task["issue_ref"] and str(task["issue_ref"]) not in md_text:
            errors.append(
                f"Task {tid} issue_ref {task['issue_ref']} missing from BACKLOG.md"
            )

    errors.extend(check_acyclic(graph))

    if errors:
        print("BACKLOG VALIDATION ERRORS:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"check_backlog_sync: OK ({len(tasks)} tasks, acyclic DAG, markdown synced)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
