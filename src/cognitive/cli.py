from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence

from .service import MissionExecutorService

# ANSI Color constants
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BLUE = "\033[94m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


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

    current_bundle = None

    def on_step_update(step, event, diagnostics=None):
        if event == "started":
            print(f"\n{BLUE}●{RESET} {BOLD}Step {step.id} started:{RESET} {step.title}")
        elif event == "completed":
            status_color = GREEN if diagnostics and diagnostics.failure_class == "none" else RED
            status_text = "completed" if diagnostics and diagnostics.failure_class == "none" else "failed"
            score = diagnostics.overall_score if diagnostics else 0.0
            print(f"{status_color}✓{RESET} {BOLD}Step {step.id} {status_text}:{RESET} score={score:.2f}")

    service = MissionExecutorService(
        workspace_root=args.workspace_root, mode=args.mode, on_step_update=on_step_update
    )
    print(f"{CYAN}{BOLD}JeanBot interactive shell ({args.mode} mode){RESET}")
    print(f"Workspace: {args.workspace_root} ({args.workspace_id})")
    print("Type 'exit' or 'quit' to end session. Type 'help' for commands.")

    last_result = None
    mission_id = f"shell-{uuid.uuid4().hex[:8]}"
    history: list[str] = []

    while True:
        try:
            prompt = f"\n{GREEN}jeanbot{RESET}> "
            line = input(prompt).strip()
            if not line:
                continue
            if line.lower() in ("exit", "quit"):
                break

            history.append(line)

            if line.lower() == "help":
                print(f"{BOLD}Commands:{RESET}")
                print("  help              Show this help")
                print("  history           Show command history")
                print("  status            Show current mission status")
                print("  artifacts         List mission artifacts")
                print("  view <path|id>    View artifact content")
                print("  exit | quit       Exit shell")
                print("  <objective>       Plan and execute a mission")
                print("  refine <feedback> Refine the last mission result with feedback")
                continue

            if line.lower() == "history":
                for i, cmd in enumerate(history, 1):
                    print(f"  {i:3}  {cmd}")
                continue

            if line.lower() == "status":
                if not current_bundle or not current_bundle.record.plan:
                    print("No active mission.")
                    continue

                print(f"\n{BOLD}Mission Status:{RESET} {current_bundle.record.objective.title}")
                for step in current_bundle.record.plan.steps:
                    status_icon = "○"
                    color = RESET
                    if step.status == "completed":
                        status_icon = "✓"
                        color = GREEN
                    elif step.status == "running":
                        status_icon = "●"
                        color = BLUE
                    elif step.status == "ready":
                        status_icon = "▶"
                        color = YELLOW

                    print(f"  {color}{status_icon}{RESET} {step.id:10} {step.status:10} {step.title}")
                continue

            if line.lower() == "artifacts":
                if not last_result or not last_result.artifacts:
                    print("No artifacts found.")
                    continue

                print(f"\n{BOLD}Mission Artifacts:{RESET}")
                for i, artifact in enumerate(last_result.artifacts, 1):
                    print(f"  {i:2}. {BOLD}{artifact.title}{RESET} ({artifact.kind})")
                    print(f"      Path: {artifact.path}")
                continue

            if line.lower().startswith("view "):
                target = line[5:].strip()
                if not target:
                    print("Usage: view <path|id>")
                    continue

                path = Path(target)
                # Try to find by index if target is a number
                if target.isdigit() and last_result and last_result.artifacts:
                    idx = int(target) - 1
                    if 0 <= idx < len(last_result.artifacts):
                        path = Path(last_result.artifacts[idx].path)

                if not path.exists():
                    print(f"File not found: {path}")
                    continue

                print(f"\n{CYAN}{BOLD}--- Viewing: {path.name} ---{RESET}")
                print(path.read_text(encoding="utf-8"))
                print(f"{CYAN}{BOLD}--- End of file ---{RESET}")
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

            print(f"\n{BLUE}Planning mission...{RESET}")
            current_bundle = await service.plan_mission(payload)

            print(f"\n{BOLD}Proposed Plan:{RESET}")
            for step in current_bundle.record.plan.steps:
                print(f"  - {BOLD}{step.id}{RESET}: {step.title}")

            confirm = input(f"\nProceed with execution? [Y/n]: ").strip().lower()
            if confirm and confirm != 'y':
                print("Execution cancelled.")
                continue

            print(f"\n{GREEN}Executing: {title}{RESET}")
            last_result = await service.execute_bundle(current_bundle)

            print(f"\n{BOLD}Mission Result:{RESET}")
            status_color = GREEN if last_result.status == "completed" else RED
            print(f"Status: {status_color}{last_result.status}{RESET}")
            print(f"Summary: {last_result.verification_summary}")
            if last_result.artifacts:
                print(f"Artifacts: {len(last_result.artifacts)}")
                for artifact in last_result.artifacts:
                    print(f"  - {artifact.title}: {artifact.path}")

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
