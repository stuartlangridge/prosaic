#!/usr/bin/env python3
"""Manage Prosaic's structured implementation status.

The JSON file is authoritative. IMPLEMENTATION_STATUS.md is generated.
Uses only the Python standard library.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

STATUSES = {"pending", "in_progress", "blocked", "completed", "deferred"}


def root_dir() -> Path:
    override = os.environ.get("PROSAIC_STATUS_ROOT")
    return Path(override).resolve() if override else Path(__file__).resolve().parents[1]


def status_path() -> Path:
    return root_dir() / "project-status.json"


def markdown_path() -> Path:
    return root_dir() / "IMPLEMENTATION_STATUS.md"


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def load_status() -> dict:
    path = status_path()
    if not path.exists():
        raise ValueError(f"Missing {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    validate(data)
    return data


def validate(data: dict) -> None:
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("project-status.json must be an object with version: 1")
    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        raise ValueError("'tasks' must be a list")
    ids = [t.get("id") for t in tasks]
    if any(not isinstance(x, str) or not x for x in ids) or len(ids) != len(set(ids)):
        raise ValueError("Every task must have a unique, non-empty string id")
    known = set(ids)
    for task in tasks:
        if task.get("status") not in STATUSES:
            raise ValueError(f"{task.get('id')}: invalid status {task.get('status')!r}")
        if not isinstance(task.get("acceptance"), list):
            raise ValueError(f"{task.get('id')}: acceptance must be a list")
        criterion_ids = [c.get("id") for c in task["acceptance"]]
        if len(criterion_ids) != len(set(criterion_ids)):
            raise ValueError(f"{task.get('id')}: duplicate acceptance criterion id")
        for dep in task.get("dependencies", []):
            if dep not in known:
                raise ValueError(f"{task.get('id')}: unknown dependency {dep}")
            if dep == task["id"]:
                raise ValueError(f"{task.get('id')}: cannot depend on itself")
        for criterion in task["acceptance"]:
            if not isinstance(criterion.get("verified", False), bool):
                raise ValueError(f"{task.get('id')}/{criterion.get('id')}: verified must be boolean")
    # Detect dependency cycles.
    by_id = {t["id"]: t for t in tasks}
    visiting, visited = set(), set()
    def visit(task_id):
        if task_id in visiting:
            raise ValueError(f"Dependency cycle involving {task_id}")
        if task_id in visited:
            return
        visiting.add(task_id)
        for dep in by_id[task_id].get("dependencies", []):
            visit(dep)
        visiting.remove(task_id)
        visited.add(task_id)
    for task_id in ids:
        visit(task_id)
    current = data.get("current_next_task")
    if current is not None and current not in known:
        raise ValueError(f"current_next_task references unknown task {current}")


def save_status(data: dict) -> None:
    validate(data)
    data["last_updated"] = dt.date.today().isoformat()
    path = status_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    atomic_write(path, payload)


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise


def by_id(data: dict, task_id: str) -> dict:
    for task in data["tasks"]:
        if task["id"] == task_id:
            return task
    raise ValueError(f"Unknown task: {task_id}")


def dependencies_complete(data: dict, task: dict) -> bool:
    return all(by_id(data, dep)["status"] == "completed" for dep in task.get("dependencies", []))


def next_task(data: dict):
    current = data.get("current_next_task")
    if current:
        task = by_id(data, current)
        if task["status"] in {"pending", "in_progress"} and dependencies_complete(data, task):
            return task
    candidates = [
        t for t in data["tasks"]
        if t["status"] in {"pending", "in_progress"} and dependencies_complete(data, t)
    ]
    return sorted(candidates, key=lambda t: (t.get("priority", 999), t["id"]))[0] if candidates else None


def render(data: dict) -> str:
    lines = [
        "# Prosaic Implementation Status",
        "",
        "> GENERATED FILE — DO NOT EDIT BY HAND.",
        "> Edit `project-status.json` and run `python tools/project_status.py render`.",
        "",
        f"Last updated: {data.get('last_updated', 'not recorded')}",
        "",
        "## Current position",
        "",
        data.get("project_position", "No current-position summary recorded."),
        "",
        "## Current next task",
        ""
    ]
    nxt = next_task(data)
    if nxt:
        lines += [f"**{nxt['id']} — {nxt['title']}** ({nxt['status']})", "", nxt.get("description", ""), ""]
        if nxt.get("dependencies"):
            lines += ["Dependencies: " + ", ".join(nxt["dependencies"]), ""]
    else:
        lines += ["No currently actionable task is recorded.", ""]
    lines += ["## Baseline recorded from source inspection", ""]
    for item in data.get("baseline", []):
        lines += [f"- {item}"]
    lines += ["", "## Outstanding and deferred work", ""]
    categories = {}
    for task in data["tasks"]:
        if task["status"] != "completed":
            categories.setdefault(task.get("category", "Other"), []).append(task)
    if not categories:
        lines += ["No outstanding tasks.", ""]
    for category in sorted(categories):
        lines += [f"### {category}", ""]
        for task in sorted(categories[category], key=lambda t: (t.get("priority", 999), t["id"])):
            mark = "x" if task["status"] == "deferred" else " "
            lines += [f"- [{mark}] **{task['id']} — {task['title']}** — `{task['status']}`"]
            if task.get("description"):
                lines += [f"  {task['description']}"]
            if task.get("dependencies"):
                lines += ["  Dependencies: " + ", ".join(task["dependencies"])]
            for criterion in task.get("acceptance", []):
                tick = "x" if criterion.get("verified") else " "
                evidence = f" — Evidence: {criterion['evidence']}" if criterion.get("evidence") else ""
                lines += [f"  - [{tick}] {criterion['id']}: {criterion['description']}{evidence}"]
            if task.get("blocked_reason"):
                lines += [f"  Blocked because: {task['blocked_reason']}"]
            lines += [""]
    lines += ["## Completed work", ""]
    completed = [t for t in data["tasks"] if t["status"] == "completed"]
    if not completed:
        lines += ["No tasks have been signed off as complete in this tracker.", ""]
    for task in sorted(completed, key=lambda t: (t.get("completion") or {}).get("completed_at", "")):
        comp = task.get("completion") or {}
        lines += [f"### {task['id']} — {task['title']}", "",
                  f"- Completed: {comp.get('completed_at', 'date not recorded')}",
                  f"- Implementation commit: `{comp.get('commit', 'not recorded')}`",
                  f"- Sign-off: {comp.get('signoff', 'not recorded')}"]
        for criterion in task.get("acceptance", []):
            lines += [f"- [x] {criterion['id']}: {criterion['description']}"]
        for evidence in task.get("verification", []):
            lines += [f"- Verification evidence: {evidence}"]
        lines += [""]
    lines += ["## Decisions and working rules", ""]
    for item in data.get("decisions", []):
        lines += [f"- {item}"]
    lines += [""]
    return "\n".join(lines)


def render_to_disk(data: dict) -> None:
    atomic_write(markdown_path(), render(data))


def git_commit_exists(commit: str) -> bool:
    try:
        subprocess.run(
            ["git", "cat-file", "-e", f"{commit}^{{commit}}"],
            cwd=root_dir(), check=True, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False



def add_tasks(data: dict, proposed: list[dict]) -> dict:
    """Return a validated copy of data with complete new task records."""
    if not isinstance(proposed, list) or not proposed:
        raise ValueError("task file must contain a non-empty JSON list")

    result = copy.deepcopy(data)
    existing = {task["id"] for task in result["tasks"]}
    incoming = [task.get("id") for task in proposed if isinstance(task, dict)]

    if len(incoming) != len(proposed):
        raise ValueError("every proposed task must be a JSON object")
    if any(not isinstance(task_id, str) or not task_id for task_id in incoming):
        raise ValueError("every proposed task must have a non-empty string id")
    if len(incoming) != len(set(incoming)):
        raise ValueError("duplicate task IDs in input")
    duplicates = existing.intersection(incoming)
    if duplicates:
        raise ValueError("task ID already exists: " + ", ".join(sorted(duplicates)))

    required = {
        "id", "title", "category", "status", "priority", "description",
        "dependencies", "acceptance", "verification", "completion",
        "blocked_reason",
    }
    for task in proposed:
        missing = required - set(task)
        if missing:
            raise ValueError(
                f"{task.get('id', '<unknown>')}: required fields missing: "
                + ", ".join(sorted(missing))
            )
        if task["status"] != "pending":
            raise ValueError(f"{task['id']}: new tasks must start pending")
        if not isinstance(task["title"], str) or not task["title"].strip():
            raise ValueError(f"{task['id']}: title must be non-empty")
        if not isinstance(task["category"], str) or not task["category"].strip():
            raise ValueError(f"{task['id']}: category must be non-empty")
        if isinstance(task["priority"], bool) or not isinstance(task["priority"], int):
            raise ValueError(f"{task['id']}: priority must be an integer")
        if not isinstance(task["description"], str) or not task["description"].strip():
            raise ValueError(f"{task['id']}: description must be non-empty")
        if not isinstance(task["dependencies"], list):
            raise ValueError(f"{task['id']}: dependencies must be a list")
        if not isinstance(task["acceptance"], list) or not task["acceptance"]:
            raise ValueError(f"{task['id']}: acceptance must be a non-empty list")
        criterion_ids = []
        for criterion in task["acceptance"]:
            if not isinstance(criterion, dict) or not {
                "id", "description", "verified", "evidence"
            }.issubset(criterion):
                raise ValueError(f"{task['id']}: malformed acceptance criterion")
            if criterion["verified"] is not False or criterion["evidence"] is not None:
                raise ValueError(f"{task['id']}: new criteria must be unverified")
            criterion_ids.append(criterion["id"])
        if len(criterion_ids) != len(set(criterion_ids)):
            raise ValueError(f"{task['id']}: duplicate acceptance criterion IDs")
        if task["verification"] != [] or task["completion"] is not None:
            raise ValueError(f"{task['id']}: new tasks cannot have prior verification/completion")
        if task["blocked_reason"] is not None:
            raise ValueError(f"{task['id']}: new tasks cannot have a blocked reason")

    result["tasks"].extend(copy.deepcopy(proposed))
    validate(result)
    return result


def cmd_add(args):
    data = load_status()
    proposed = json.loads(args.file.read_text(encoding="utf-8"))
    result = add_tasks(data, proposed)
    save_status(result)
    render_to_disk(result)
    print(f"Added {len(proposed)} task(s): " + ", ".join(t["id"] for t in proposed))
    return 0

def cmd_list(args):
    data = load_status()
    for task in sorted(data["tasks"], key=lambda t: (t.get("priority", 999), t["id"])):
        print(f"{task['id']:10} {task['status']:12} {task['title']}")
    return 0


def cmd_show(args):
    data = load_status()
    task = by_id(data, args.task_id)
    print(f"{task['id']} — {task['title']} [{task['status']}]")
    print(task.get("description", ""))
    print("Dependencies:", ", ".join(task.get("dependencies", [])) or "none")
    for c in task["acceptance"]:
        state = "VERIFIED" if c.get("verified") else "NOT VERIFIED"
        print(f"  [{state}] {c['id']}: {c['description']}")
        if c.get("evidence"):
            print(f"      Evidence: {c['evidence']}")
    return 0


def cmd_next(args):
    data = load_status()
    task = next_task(data)
    if not task:
        print("No actionable task.")
        return 0
    print(f"{task['id']} — {task['title']}")
    print(task.get("description", ""))
    return 0


def cmd_start(args):
    data = load_status()
    task = by_id(data, args.task_id)
    if task["status"] not in {"pending", "in_progress"}:
        raise ValueError("Only pending or in-progress tasks can be started; unblock or deliberately reactivate it first")
    if not dependencies_complete(data, task):
        raise ValueError("Cannot start: incomplete dependencies: " + ", ".join(
            d for d in task.get("dependencies", []) if by_id(data, d)["status"] != "completed"))
    task["status"] = "in_progress"
    task["blocked_reason"] = None
    save_status(data)
    render_to_disk(data)
    print(f"Started {task['id']}")
    return 0


def cmd_block(args):
    data = load_status()
    task = by_id(data, args.task_id)
    task["status"] = "blocked"
    task["blocked_reason"] = args.reason
    save_status(data)
    render_to_disk(data)
    print(f"Blocked {task['id']}")
    return 0


def cmd_unblock(args):
    data = load_status()
    task = by_id(data, args.task_id)
    if task["status"] != "blocked":
        raise ValueError("Task is not blocked")
    task["status"] = "pending"
    task["blocked_reason"] = None
    save_status(data)
    render_to_disk(data)
    print(f"Unblocked {task['id']}")
    return 0


def cmd_verify(args):
    data = load_status()
    task = by_id(data, args.task_id)
    if task["status"] not in {"in_progress", "pending"}:
        raise ValueError("Only pending or in-progress tasks can have criteria verified")
    matches = [c for c in task["acceptance"] if c["id"] == args.criterion]
    if not matches:
        raise ValueError(f"Unknown criterion {args.criterion} for {task['id']}")
    criterion = matches[0]
    criterion["verified"] = True
    criterion["evidence"] = args.evidence
    task.setdefault("verification", []).append(
        f"{criterion['id']}: {args.evidence}"
    )
    save_status(data)
    render_to_disk(data)
    print(f"Verified {task['id']}/{criterion['id']}")
    return 0


def cmd_complete(args):
    data = load_status()
    task = by_id(data, args.task_id)
    if task["status"] not in {"pending", "in_progress"}:
        raise ValueError("Only pending or in-progress tasks can be completed")
    if not dependencies_complete(data, task):
        raise ValueError("Cannot complete: dependencies are not all completed")
    missing = [c["id"] for c in task["acceptance"] if not c.get("verified")]
    if missing:
        raise ValueError("Cannot complete: acceptance criteria not verified: " + ", ".join(missing))
    if not git_commit_exists(args.commit):
        raise ValueError(f"Git commit {args.commit!r} cannot be resolved in this checkout")
    task["status"] = "completed"
    task["blocked_reason"] = None
    task["completion"] = {
        "completed_at": now(),
        "commit": args.commit,
        "signoff": args.signoff
    }
    # Advance the pointer to the next actionable task if this was current.
    if data.get("current_next_task") == task["id"]:
        data["current_next_task"] = None
        candidate = next_task(data)
        data["current_next_task"] = candidate["id"] if candidate else None
    save_status(data)
    render_to_disk(data)
    print(f"Completed and signed off {task['id']}")
    return 0


def cmd_set_next(args):
    data = load_status()
    task = by_id(data, args.task_id)
    if task["status"] not in {"pending", "in_progress"}:
        raise ValueError("Next task must be pending or in progress")
    if not dependencies_complete(data, task):
        raise ValueError("Next task has incomplete dependencies")
    data["current_next_task"] = task["id"]
    save_status(data)
    render_to_disk(data)
    print(f"Current next task is {task['id']}")
    return 0


def cmd_defer(args):
    data = load_status()
    task = by_id(data, args.task_id)
    if task["status"] == "completed":
        raise ValueError("A completed task cannot be deferred")
    task["status"] = "deferred"
    task["blocked_reason"] = args.reason
    if data.get("current_next_task") == task["id"]:
        data["current_next_task"] = None
    save_status(data)
    render_to_disk(data)
    print(f"Deferred {task['id']}")
    return 0


def cmd_render(args):
    data = load_status()
    render_to_disk(data)
    print(f"Generated {markdown_path()}")
    return 0


def cmd_check(args):
    data = load_status()
    expected = render(data)
    path = markdown_path()
    actual = path.read_text(encoding="utf-8") if path.exists() else None
    if actual != expected:
        print("IMPLEMENTATION_STATUS.md is missing or out of date. Run: python tools/project_status.py render", file=sys.stderr)
        return 1
    print("Status Markdown is up to date.")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    def add(name, fn, help_text):
        p = sub.add_parser(name, help=help_text)
        p.set_defaults(func=fn)
        return p
    p = add("add", cmd_add, "Add tasks from a JSON file")
    p.add_argument("--file", type=Path, required=True)
    add("list", cmd_list, "List all tasks")
    p = add("show", cmd_show, "Show one task and its criteria")
    p.add_argument("task_id")
    add("next", cmd_next, "Show the next actionable task")
    p = add("start", cmd_start, "Mark a task in progress")
    p.add_argument("task_id")
    p = add("block", cmd_block, "Block a task")
    p.add_argument("task_id"); p.add_argument("--reason", required=True)
    p = add("unblock", cmd_unblock, "Return a blocked task to pending")
    p.add_argument("task_id")
    p = add("verify", cmd_verify, "Record evidence for one acceptance criterion")
    p.add_argument("task_id"); p.add_argument("--criterion", required=True); p.add_argument("--evidence", required=True)
    p = add("complete", cmd_complete, "Sign off a task after all criteria are verified")
    p.add_argument("task_id"); p.add_argument("--commit", required=True); p.add_argument("--signoff", required=True)
    p = add("set-next", cmd_set_next, "Set the current next task explicitly")
    p.add_argument("task_id")
    p = add("defer", cmd_defer, "Defer a task")
    p.add_argument("task_id"); p.add_argument("--reason", required=True)
    add("render", cmd_render, "Regenerate IMPLEMENTATION_STATUS.md")
    add("check", cmd_check, "Check generated Markdown is current")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
