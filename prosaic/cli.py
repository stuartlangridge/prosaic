import argparse
import sys

from prosaic import __version__
from prosaic.orchestration import create_run, load_run
from prosaic.runner import WorkflowError, run_workflow
from prosaic.projects import (
    create_project,
    find_project,
    list_prompts,
)
from prosaic.verify import verify_project


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="prosaic",
        description="Local-first AI agent orchestration.",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    commands = parser.add_subparsers(dest="command", required=True)

    new = commands.add_parser("new", help="Create a Prosaic project")
    new.add_argument("name", help="Project directory to create")

    commands.add_parser("list", help="List project prompts")
    commands.add_parser("verify", help="Verify project and host services")
    run = commands.add_parser("run", help="Run the analyst/coder/reviewer workflow")
    run.add_argument(
        "--max-revisions",
        type=int,
        default=2,
        help="Maximum coder revisions after the initial implementation (default: 2)",
    )
    run.add_argument(
        "--max-coder-iterations",
        type=int,
        default=3,
        help="Maximum implementation iterations per coder attempt (default: 3)",
    )

    run.add_argument(
        "--temporarily-skip-analyst",
        action="store_true",
        help="Skip the analyst and reuse the existing worklog/analysis.md",
    )

    runs = commands.add_parser("runs", help="Manage orchestration runs")
    run_commands = runs.add_subparsers(
        dest="run_command",
        required=True,
    )

    create = run_commands.add_parser("create", help="Create a run record")
    create.add_argument(
        "--max-revisions",
        type=int,
        default=2,
        help="Maximum coder revisions after the initial implementation (default: 2)",
    )

    show = run_commands.add_parser("show", help="Show run status")
    show.add_argument("run_id", help="Run ID to inspect")

    return parser


def print_run(state: dict) -> None:
    print(f"Run: {state['run_id']}")
    print(f"Project: {state['project']}")
    print(f"Status: {state['status']}")
    print(f"Current role: {state['current_role'] or 'none'}")
    print(
        f"Revisions: {state['revisions']}/{state['max_revisions']}"
    )
    print(f"Created: {state['created_at']}")
    print(f"Updated: {state['updated_at']}")

    if state["review_verdict"]:
        print(f"Review verdict: {state['review_verdict']}")

    print("Attempts:")
    if not state["attempts"]:
        print("  None")
    else:
        for index, attempt in enumerate(state["attempts"], start=1):
            print(
                f"  {index}. {attempt['role']}: {attempt['status']}"
                f" (revision {attempt['revision']})"
            )
            if attempt["verdict"]:
                print(f"     Verdict: {attempt['verdict']}")
            if attempt["error"]:
                print(f"     Error: {attempt['error']}")


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        if args.command == "new":
            project = create_project(args.name)
            print(f"Created Prosaic project: {project}")
            print("Directories: source, worklog, prompts, scaffolding")
            print("Default prompts: analyst, coder, reviewer")
            return 0

        project = find_project()

        if project is None:
            print(
                "Error: not inside a Prosaic project. "
                "Run 'prosaic new myproj' first.",
                file=sys.stderr,
            )
            return 1

        if args.command == "run":
            state = run_workflow(
                project,
                max_revisions=args.max_revisions,
                max_coder_iterations=args.max_coder_iterations,
                skip_analyst=args.temporarily_skip_analyst,
            )
            print_run(state)
            if state["status"] == "approved":
                return 0
            if state["status"] in (
                "revisions_exhausted",
                "coder_iterations_exhausted",
            ):
                return 2
            return 1

        if args.command == "list":
            prompts = list_prompts(project)

            print(f"Project: {project.name}")
            print("Available prompts:")

            if not prompts:
                print("  No prompts found.")
            else:
                for prompt in prompts:
                    print(f"  {prompt.stem}")

            return 0

        if args.command == "verify":
            return 0 if verify_project(project) else 1

        if args.command == "runs":
            if args.run_command == "create":
                state = create_run(
                    project,
                    max_revisions=args.max_revisions,
                )
                print("Created orchestration run.")
                print_run(state)
                print(
                    "State file: "
                    f"worklog/runs/{state['run_id']}/state.json"
                )
                return 0

            if args.run_command == "show":
                print_run(load_run(project, args.run_id))
                return 0

    except (OSError, ValueError, FileExistsError, WorkflowError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 1
