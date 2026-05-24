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

    status_parser = subparsers.add_parser("status", help="Show mission status and metrics")
    status_parser.add_argument("--workspace-root", required=True, help="Workspace root path")
    status_parser.add_argument("--mission-id", help="Mission ID (defaults to last mission)")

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

    # ANSI colors
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    RESET = "\033[0m"
    BOLD = "\033[1m"

    while True:
        try:
            line = input("\njeanbot> ").strip()
            if not line:
                continue
            if line.lower() in ("exit", "quit"):
                break

            history.append(line)

            if line.lower() == "help":
                print("Commands:")
                print("  help              Show this help")
                print("  history           Show command history")
                print("  status            Show status of the last mission")
                print("  exit | quit       Exit shell")
                print("  <objective>       Plan and execute a mission")
                print("  refine <feedback> Refine the last mission result with feedback")
                continue

            if line.lower() == "history":
                for i, cmd in enumerate(history, 1):
                    print(f"  {i:3}  {cmd}")
                continue

            if line.lower() == "status":
                if not last_result:
                    print("No mission executed yet.")
                else:
                    status_color = GREEN if last_result.status == "completed" else RED
                    print(f"\n{BOLD}Last Mission Status:{RESET}")
                    print(f"  ID: {last_result.mission_id}")
                    print(f"  Status: {status_color}{last_result.status}{RESET}")
                    print(f"  Summary: {last_result.verification_summary}")
                    if last_result.artifacts:
                        print(f"  Artifacts: {len(last_result.artifacts)}")
                        for art in last_result.artifacts:
                            print(f"    - {art.title}: {art.path}")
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
                # Keep the same mission_id for refinement context
                current_mission_id = last_result.mission_id
            else:
                objective = line
                title = f"Mission: {line[:30]}..."
                current_mission_id = f"shell-{uuid.uuid4().hex[:8]}"

            payload = {
                "mission_id": current_mission_id,
                "workspace_id": args.workspace_id,
                "title": title,
                "objective": objective,
                "mode": args.mode,
            }

            print(f"Executing: {BOLD}{title}{RESET} ({current_mission_id})")
            last_result = await service.execute_payload(payload)

            status_color = GREEN if last_result.status == "completed" else RED
            print(f"\nStatus: {status_color}{last_result.status}{RESET}")
            print(f"Summary: {last_result.verification_summary}")

            if last_result.step_reports:
                print(f"\n{BOLD}Step Breakdown:{RESET}")
                for report in last_result.step_reports:
                    step_status = "✓" if report.diagnostics and report.diagnostics.failure_class == "none" else "✗"
                    step_color = GREEN if step_status == "✓" else RED
                    print(f"  {step_color}{step_status}{RESET} {report.step_id}: {report.summary}")

            if last_result.artifacts:
                print(f"\n{BOLD}Artifacts ({len(last_result.artifacts)}):{RESET}")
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

    if args.command == "status":
        service = MissionExecutorService(workspace_root=args.workspace_root)
        mission_id = args.mission_id or service.get_last_mission_id()
        if not mission_id:
            return {"command": "status", "error": "No missions found in workspace."}

        summary = service.get_mission_run_summary(mission_id)
        if not summary:
            return {"command": "status", "error": f"Mission summary not found for {mission_id}"}

        return {
            "command": "status",
            "mission_id": mission_id,
            "title": summary.get("mission", {}).get("title"),
            "status": summary.get("result", {}).get("status"),
            "verification_summary": summary.get("result", {}).get("verification_summary"),
            "metrics": summary.get("result", {}).get("metrics"),
            "artifact_paths": summary.get("artifact_paths", []),
        }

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
