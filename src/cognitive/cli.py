from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence

from .service import MissionExecutorService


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

    # ANSI colors
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    BOLD = "\033[1m"
    RESET = "\033[0m"

    service = MissionExecutorService(workspace_root=args.workspace_root, mode=args.mode)
    print(f"{BOLD}JeanBot interactive shell{RESET} ({BLUE}{args.mode}{RESET} mode)")
    print(f"Workspace: {YELLOW}{args.workspace_root}{RESET} ({args.workspace_id})")
    print("Type 'exit' or 'quit' to end session. Type 'help' for commands.")

    last_result = None
    mission_id = f"shell-{uuid.uuid4().hex[:8]}"
    history: list[str] = []

    while True:
        try:
            line = input(f"\n{BOLD}jeanbot>{RESET} ").strip()
            if not line:
                continue
            if line.lower() in ("exit", "quit"):
                break

            history.append(line)

            if line.lower() == "help":
                print(f"{BOLD}Commands:{RESET}")
                print("  help              Show this help")
                print("  history           Show command history")
                print("  plan <objective>  Decompose objective into steps without executing")
                print("  status [id]       Show status of a mission (defaults to last)")
                print("  refine <feedback> Refine the last mission result with feedback")
                print("  exit | quit       Exit shell")
                print("  <objective>       Plan and execute a mission")
                continue

            if line.lower() == "history":
                for i, cmd in enumerate(history, 1):
                    print(f"  {i:3}  {cmd}")
                continue

            if line.lower().startswith("status"):
                parts = line.split(maxsplit=1)
                target_id = parts[1] if len(parts) > 1 else service.get_last_mission_id()
                if not target_id:
                    print("No missions found.")
                    continue

                summary = service.get_mission_run_summary(target_id)
                if not summary:
                    print(f"Mission {target_id} not found.")
                    continue

                res = summary.get("result", {})
                status_color = GREEN if res.get("status") == "completed" else RED
                print(f"\n{BOLD}Mission:{RESET} {summary['mission']['title']} ({target_id})")
                print(f"{BOLD}Status:{RESET} {status_color}{res.get('status')}{RESET}")
                print(f"{BOLD}Summary:{RESET} {res.get('verification_summary')}")

                reports = res.get("step_reports", [])
                if reports:
                    print(f"\n{BOLD}Steps:{RESET}")
                    for r in reports:
                        diag = r.get("diagnostics") or {}
                        s_color = GREEN if diag.get("failure_class") == "none" else RED
                        print(f"  - {r['step_id']}: {s_color}{diag.get('failure_class', 'unknown')}{RESET}")

                artifacts = res.get("artifacts", [])
                if artifacts:
                    print(f"\n{BOLD}Artifacts:{RESET}")
                    for a in artifacts:
                        print(f"  - {a['title']}: {YELLOW}{a['path']}{RESET}")
                continue

            if line.lower().startswith("plan "):
                objective = line[5:].strip()
                payload = {
                    "workspace_id": args.workspace_id,
                    "title": f"Plan: {objective[:30]}...",
                    "objective": objective,
                }
                plan = service.plan_mission(payload)
                print(f"\n{BOLD}Mission Plan:{RESET}")
                print(f"Summary: {plan.summary}")
                print(f"{BOLD}Steps:{RESET}")
                for i, step in enumerate(plan.steps, 1):
                    print(f"  {i}. {BOLD}{step.title}{RESET} ({step.capability})")
                    print(f"     {step.description}")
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
                # Reuse mission_id for refinement context
                mission_id = last_result.mission_id
            else:
                objective = line
                title = f"Mission: {line[:30]}..."
                mission_id = f"shell-{uuid.uuid4().hex[:8]}"

            payload = {
                "mission_id": mission_id,
                "workspace_id": args.workspace_id,
                "title": title,
                "objective": objective,
                "mode": args.mode,
            }

            print(f"Executing: {BOLD}{title}{RESET}")
            last_result = await service.execute_payload(payload)

            status_color = GREEN if last_result.status == "completed" else RED
            print(f"\n{BOLD}Status:{RESET} {status_color}{last_result.status}{RESET}")
            print(f"{BOLD}Summary:{RESET} {last_result.verification_summary}")
            if last_result.artifacts:
                print(f"\n{BOLD}Artifacts: {len(last_result.artifacts)}{RESET}")
                for artifact in last_result.artifacts:
                    print(f"  - {artifact.title}: {YELLOW}{artifact.path}{RESET}")

        except KeyboardInterrupt:
            print(f"\n{YELLOW}Interrupt received, type 'exit' to quit.{RESET}")
        except Exception as e:
            print(f"\n{RED}Error: {e}{RESET}")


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
