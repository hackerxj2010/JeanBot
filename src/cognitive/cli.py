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


class ANSI:
    OKBLUE = "\033[94m"
    OKGREEN = "\033[92m"
    FAIL = "\033[91m"
    ENDC = "\033[0m"
    BOLD = "\033[1m"


async def run_shell(args: argparse.Namespace):
    try:
        import readline  # Enable history and line editing
    except ImportError:
        pass

    service = MissionExecutorService(workspace_root=args.workspace_root, mode=args.mode)
    print(f"{ANSI.BOLD}JeanBot interactive shell{ANSI.ENDC} ({args.mode} mode)")
    print(f"Workspace: {args.workspace_root} ({args.workspace_id})")
    print("Type 'exit' or 'quit' to end session. Type 'help' for commands.")

    last_result = None
    mission_id = f"shell-{uuid.uuid4().hex[:8]}"
    history: list[str] = []

    def on_step_update(step_id: str, status: str):
        color = ANSI.OKBLUE if status == "started" else ANSI.OKGREEN if status == "completed" else ANSI.FAIL
        print(f"  [{color}{status.upper()}{ANSI.ENDC}] {step_id}")

    async def handle_view(path_str: str):
        try:
            path = Path(path_str)
            # Basic path safety check
            if not str(path.absolute()).startswith(str(Path(args.workspace_root).absolute())):
                print(f"{ANSI.FAIL}Error: Access denied to path outside workspace root.{ANSI.ENDC}")
                return

            if not path.exists():
                print(f"{ANSI.FAIL}Error: File not found: {path_str}{ANSI.ENDC}")
                return

            if path.is_dir():
                print(f"Directory: {path_str}")
                for item in sorted(path.iterdir()):
                    print(f"  {'DIR ' if item.is_dir() else 'FILE'} {item.name}")
                return

            # Skip binary files
            with open(path, "rb") as f:
                chunk = f.read(8000)
                if b"\x00" in chunk:
                    print(f"{ANSI.FAIL}Error: Binary file cannot be displayed.{ANSI.ENDC}")
                    return

            print(f"\n{ANSI.BOLD}--- {path_str} ---{ANSI.ENDC}")
            print(path.read_text(encoding="utf-8"))
            print(f"{ANSI.BOLD}--- END ---{ANSI.ENDC}\n")
        except Exception as e:
            print(f"{ANSI.FAIL}Error reading file: {e}{ANSI.ENDC}")

    async def handle_resume(mid: str):
        nonlocal mission_id, last_result
        try:
            payload = service.get_mission_payload(mid)
            if not payload:
                print(f"{ANSI.FAIL}Error: Mission not found or state missing for ID: {mid}{ANSI.ENDC}")
                return

            print(f"Resuming mission: {mid}")
            mission_id = mid

            last_result = await service.execute_payload(payload, on_step_update=on_step_update)
            print_result(last_result)
        except Exception as e:
            print(f"{ANSI.FAIL}Error resuming mission: {e}{ANSI.ENDC}")

    def print_result(result):
        print(f"\nStatus: {result.status}")
        print(f"Summary: {result.verification_summary}")
        if result.artifacts:
            print(f"Artifacts: {len(result.artifacts)}")
            for artifact in result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")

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
                print("  status            Show last mission status")
                print("  plan              Show current mission plan")
                print("  artifacts         List mission artifacts")
                print("  view <path>       View artifact or file content")
                print("  resume <id>       Resume mission by ID")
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
                    print("No mission run yet.")
                else:
                    print_result(last_result)
                    print(f"Metrics: {json.dumps(last_result.metrics, indent=2)}")
                continue

            if line.lower() == "artifacts":
                if not last_result or not last_result.artifacts:
                    print("No artifacts available.")
                else:
                    for a in last_result.artifacts:
                        print(f"[{a.kind}] {a.title}: {a.path}")
                continue

            if line.lower().startswith("view "):
                path_to_view = line[5:].strip()
                await handle_view(path_to_view)
                continue

            if line.lower().startswith("resume "):
                mid_to_resume = line[7:].strip()
                await handle_resume(mid_to_resume)
                continue

            if line.lower() == "plan":
                if not last_result:
                    print("No active plan.")
                else:
                    for report in last_result.step_reports:
                        status = "✓" if report.diagnostics and report.diagnostics.failure_class == "none" else "✗"
                        print(f"  {status} {report.step_id}: {report.summary[:100]}")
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

            print(f"Executing: {title}")
            last_result = await service.execute_payload(payload, on_step_update=on_step_update)
            print_result(last_result)

        except KeyboardInterrupt:
            print("\nInterrupt received, type 'exit' to quit.")
        except Exception as e:
            print(f"\n{ANSI.FAIL}Error: {e}{ANSI.ENDC}")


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
