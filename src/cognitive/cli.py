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


class InteractiveShell:
    def __init__(self, workspace_root: str, workspace_id: str, mode: str):
        self.workspace_root = workspace_root
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(
            workspace_root=workspace_root,
            mode=mode,
            on_step_update=self.on_step_update,
        )
        self.last_result = None
        self.history: list[str] = []
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"

    def on_step_update(self, step_id: str, status: str, step: Any):
        color = "\033[94m" if status == "started" else "\033[92m"
        reset = "\033[0m"
        print(f"  {color}[{status.upper()}]{reset} {step_id}: {step.title}")

    async def run(self):
        try:
            import readline
        except ImportError:
            pass

        print(f"\033[1;32mJeanBot Interactive Shell\033[0m ({self.mode} mode)")
        print(f"Workspace: {self.workspace_root} ({self.workspace_id})")
        print("Type 'help' for commands, 'exit' to quit.")

        while True:
            try:
                line = input("\njeanbot> ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    print("Exiting.")
                    break

                self.history.append(line)

                if line.lower() == "help":
                    self.show_help()
                    continue

                if line.lower() == "history":
                    for i, cmd in enumerate(self.history, 1):
                        print(f"  {i:3}  {cmd}")
                    continue

                await self.handle_objective(line)

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except EOFError:
                print("\nExiting.")
                break
            except Exception as e:
                print(f"\n\033[91mError:\033[0m {e}")

    def show_help(self):
        print("\033[1mCommands:\033[0m")
        print("  help              Show this help message")
        print("  history           Show command history")
        print("  exit | quit       Exit the shell")
        print("  <objective>       Plan and execute a new mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    async def handle_objective(self, line: str):
        if line.lower().startswith("refine "):
            if not self.last_result:
                print("Nothing to refine. Run a mission first.")
                return
            feedback = line[7:].strip()
            objective = (
                f"Refine previous mission results based on: {feedback}\n"
                f"Previous summary: {self.last_result.verification_summary}"
            )
            title = f"Refinement: {feedback[:30]}..."
        else:
            objective = line
            title = f"Mission: {line[:30]}..."

        payload = {
            "mission_id": self.mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(f"\033[1;34mPlanning mission:\033[0m {title}")
        bundle = await self.service.plan_mission(payload)

        print("\n\033[1mProposed Plan:\033[0m")
        for step in bundle.record.plan.steps:
            print(f"  - {step.id}: {step.title} ({step.capability})")
            print(f"    {step.description}")

        confirm = input("\nExecute this plan? [Y/n]: ").strip().lower()
        if confirm and confirm != "y":
            print("Execution cancelled.")
            return

        print(f"\n\033[1;34mExecuting mission...\033[0m")
        self.last_result = await self.service.execute_bundle(bundle)

        print(f"\n\033[1;32mMission Completed\033[0m")
        print(f"Status: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")

        if self.last_result.artifacts:
            print(f"\033[1mArtifacts ({len(self.last_result.artifacts)}):\033[0m")
            for artifact in self.last_result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")


async def run_shell(args: argparse.Namespace):
    shell = InteractiveShell(
        workspace_root=args.workspace_root,
        workspace_id=args.workspace_id,
        mode=args.mode,
    )
    await shell.run()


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
