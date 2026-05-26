from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence

from .service import MissionExecutorService

# ANSI color codes for terminal output
COLOR_GREEN = "\033[92m"
COLOR_RED = "\033[91m"
COLOR_YELLOW = "\033[93m"
COLOR_CYAN = "\033[96m"
COLOR_RESET = "\033[0m"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="JeanBot Python mission runner")
    subparsers = parser.add_subparsers(dest="command", required=True)

    template_parser = subparsers.add_parser("write-template", help="Write a sample mission payload")
    template_parser.add_argument("--output", required=True, help="Output JSON path")

    execute_parser = subparsers.add_parser("execute", help="Execute a mission payload")
    execute_parser.add_argument("--mission-file", required=True, help="Mission payload JSON file")
    execute_parser.add_argument("--workspace-root", required=True, help="Workspace root path")

    finalize_parser = subparsers.add_parser(
        "finalize-distributed",
        help="Finalize a distributed mission payload with active_execution",
    )
    finalize_parser.add_argument("--mission-file", required=True, help="Mission payload JSON file")
    finalize_parser.add_argument("--workspace-root", required=True, help="Workspace root path")

    shell_parser = subparsers.add_parser("shell", help="Start interactive mission shell")
    shell_parser.add_argument("--workspace-root", required=True, help="Workspace root path")
    shell_parser.add_argument("--workspace-id", default="workspace-interactive", help="Workspace ID")
    shell_parser.add_argument("--mode", choices=["local", "live"], default="local", help="Execution mode")

    return parser


async def run_shell(args: argparse.Namespace):
    try:
        import readline  # Enable history and line editing
    except ImportError:
        pass

    service = MissionExecutorService(workspace_root=args.workspace_root, mode=args.mode)
    print(f"JeanBot interactive shell ({args.mode} mode)")
    print(f"Workspace: {args.workspace_root} ({args.workspace_id})")
    print("Type 'exit' or 'quit' to end session. Type 'help' for commands.")

    last_result = None
    mission_id = f"shell-{uuid.uuid4().hex[:8]}"
    history: list[str] = []

    while True:
        try:
            line = input(f"\n{COLOR_CYAN}jeanbot>{COLOR_RESET} ").strip()
            if not line:
                continue
            if line.lower() in ("exit", "quit"):
                break

            history.append(line)

            if line.lower() == "help":
                print(f"{COLOR_CYAN}Commands:{COLOR_RESET}")
                print("  help              Show this help")
                print("  history           Show command history")
                print("  status            Show status of the last mission")
                print("  plan              Show the plan of the last mission")
                print("  exit | quit       Exit shell")
                print("  <objective>       Plan and execute a mission")
                print("  refine <feedback> Refine the last mission result with feedback")
                continue

            if line.lower() == "history":
                print(f"{COLOR_CYAN}Command History:{COLOR_RESET}")
                for i, cmd in enumerate(history, 1):
                    print(f"  {i:3}  {cmd}")
                continue

            if line.lower() == "status":
                if not last_result:
                    print(f"{COLOR_YELLOW}No mission has been run yet.{COLOR_RESET}")
                    continue
                metrics = last_result.metrics
                status_color = COLOR_GREEN if last_result.status == "completed" else COLOR_RED
                print(f"{COLOR_CYAN}Mission Status:{COLOR_RESET}")
                print(f"  ID: {last_result.mission_id}")
                print(f"  Status: {status_color}{last_result.status}{COLOR_RESET}")
                print(f"  Progress: {metrics.get('completed_steps', 0)}/{metrics.get('total_steps', 0)} steps")
                print(f"  Average Score: {metrics.get('average_score', 0)}")
                continue

            if line.lower() == "plan":
                if not last_result:
                    print(f"{COLOR_YELLOW}No mission has been run yet.{COLOR_RESET}")
                    continue
                print(f"{COLOR_CYAN}Mission Plan:{COLOR_RESET}")
                for report in last_result.step_reports:
                    diag = report.diagnostics
                    status_icon = f"{COLOR_GREEN}✓{COLOR_RESET}" if diag and diag.failure_class == "none" else f"{COLOR_RED}✗{COLOR_RESET}"
                    print(f"  {status_icon} {report.step_id}: {report.summary}")
                continue

            if line.lower().startswith("refine "):
                if not last_result:
                    print("Nothing to refine. Run a mission first.")
                    continue
                feedback = line[7:].strip()
                objective = (
                    f"Refine previous mission results based on: {feedback}\n"
                    f"Previous summary: {last_result.verification_summary}"
                )
                title = f"Refinement: {feedback[:30]}..."
            else:
                objective = line
                title = f"Mission: {line[:30]}..."

            payload = {
                "mission_id": mission_id,
                "workspace_id": args.workspace_id,
                "title": title,
                "objective": objective,
                "mode": args.mode,
            }

            print(f"{COLOR_YELLOW}Executing:{COLOR_RESET} {title}")
            last_result = await service.execute_payload(payload)

            status_color = COLOR_GREEN if last_result.status == "completed" else COLOR_RED
            print(f"\n{COLOR_CYAN}Status:{COLOR_RESET} {status_color}{last_result.status}{COLOR_RESET}")
            print(f"{COLOR_CYAN}Summary:{COLOR_RESET} {last_result.verification_summary}")
            if last_result.artifacts:
                print(f"{COLOR_CYAN}Artifacts ({len(last_result.artifacts)}):{COLOR_RESET}")
                for artifact in last_result.artifacts:
                    try:
                        rel_path = Path(artifact.path).relative_to(Path(args.workspace_root).absolute())
                    except ValueError:
                        # Fallback if path is not relative to workspace_root
                        rel_path = artifact.path
                    print(f"  - {artifact.title}: {rel_path}")

        except KeyboardInterrupt:
            print("\nInterrupt received, type 'exit' to quit.")
        except Exception as e:
            print(f"\nError: {e}")


async def run_command(args: argparse.Namespace) -> dict:
    if args.command == "write-template":
        service = MissionExecutorService(workspace_root=".")
        path = service.write_payload_template(args.output)
        return {"command": "write-template", "output": str(Path(path))}

    if args.command == "shell":
        await run_shell(args)
        return {"command": "shell", "status": "exited"}

    service = MissionExecutorService(workspace_root=args.workspace_root)
    payload = service.load_payload(args.mission_file)
    if args.command == "execute":
        result = await service.execute_payload(payload)
    elif args.command == "finalize-distributed":
        result = await service.finalize_distributed_payload(payload)
    else:
        raise ValueError(f"Unsupported command: {args.command}")

    return {
        "command": args.command,
        "mission_id": result.mission_id,
        "status": result.status,
        "execution_mode": result.execution_mode,
        "verification_summary": result.verification_summary,
        "artifact_count": len(result.artifacts),
        "step_count": len(result.step_reports),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    payload = asyncio.run(run_command(args))
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
