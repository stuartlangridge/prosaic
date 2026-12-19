import argparse
import sys

from prosaic import __version__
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

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        if args.command == "new":
            project = create_project(args.name)
            print(f"Created Prosaic project: {project}")
            print("Directories: source, worklog, prompts, scaffolding")
            print("Starter prompt: prompts/analyst.md")
            return 0

        project = find_project()

        if project is None:
            print(
                "Error: not inside a Prosaic project. "
                "Run 'prosaic new myproj' first.",
                file=sys.stderr,
            )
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

    except (OSError, ValueError, FileExistsError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 1
