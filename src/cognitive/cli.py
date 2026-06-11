from __future__ import annotations

import argparse
import asyncio
import json
import os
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
    shell_parser.add_argument(
        "--mode", choices=["local", "live"], default="local", help="Execution mode"
    )

    return parser


class InteractiveShell:
    def __init__(self, workspace_root: str, workspace_id: str, mode: str):
        self.workspace_root = Path(workspace_root)
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(workspace_root=str(self.workspace_root), mode=mode)
        self.last_result = None
        self.active_mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        self.history: list[str] = []
        self.step_statuses: dict[str, str] = {}

    def on_step_update(self, step_id: str, status: str):
        self.step_statuses[step_id] = status
        icon = "⏳" if status == "started" else "✅" if status == "completed" else "❌"
        print(f"  {icon} Step {step_id}: {status}")

    async def run(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            pass

        print(f"JeanBot interactive shell ({self.mode} mode)")
        print(f"Workspace: {self.workspace_root} ({self.workspace_id})")
        print("Type 'exit' or 'quit' to end session. Type 'help' for commands.")

        while True:
            try:
                line = input("\njeanbot> ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    break

                self.history.append(line)
                parts = line.split()
                cmd = parts[0].lower()

                if cmd == "help":
                    self.show_help()
                elif cmd == "history":
                    self.show_history()
                elif cmd == "status":
                    self.show_status()
                elif cmd == "view":
                    if len(parts) < 2:
                        print("Usage: view <path>")
                    else:
                        self.view_file(parts[1])
                elif cmd == "resume":
                    if len(parts) < 2:
                        print("Usage: resume <mission_id>")
                    else:
                        await self.handle_resume(parts[1])
                elif cmd == "refine":
                    feedback = " ".join(parts[1:])
                    await self.handle_refine(feedback)
                else:
                    await self.handle_mission(line)

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show current mission status")
        print("  view <path>       View a file in the workspace")
        print("  resume <id>       Resume an existing mission")
        print("  refine <feedback> Refine the last mission result")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a new mission")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def show_status(self):
        if not self.last_result:
            print("No active mission.")
            return
        print(f"Mission: {self.active_mission_id}")
        print(f"Status: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.step_statuses:
            print("Steps:")
            for sid, status in self.step_statuses.items():
                print(f"  - {sid}: {status}")

    def view_file(self, path_str: str):
        try:
            target_path = (self.workspace_root / path_str).resolve()
            if not str(target_path).startswith(str(self.workspace_root.resolve())):
                print(f"Error: Access denied. {path_str} is outside workspace.")
                return

            if not target_path.exists():
                print(f"Error: File {path_str} not found.")
                return

            if target_path.is_dir():
                print(f"Directory: {path_str}")
                for p in sorted(target_path.iterdir()):
                    suffix = "/" if p.is_dir() else ""
                    print(f"  {p.name}{suffix}")
                return

            # Safety check for file size
            stats = target_path.stat()
            if stats.st_size > 1024 * 1024:
                print(f"Error: File too large to view ({stats.st_size} bytes).")
                return

            content = target_path.read_text(encoding="utf-8")
            # Binary check
            if "\0" in content[:8000]:
                print(f"Error: File appears to be binary.")
                return

            print(f"--- {path_str} ---")
            print(content)
            print("--- END ---")
        except Exception as e:
            print(f"Error viewing file: {e}")

    async def handle_resume(self, mission_id: str):
        payload = self.service.get_mission_payload(mission_id)
        if not payload:
            print(f"Error: Mission {mission_id} not found.")
            return

        print(f"Resuming mission: {mission_id}")
        self.active_mission_id = mission_id
        self.step_statuses = {}
        self.last_result = await self.service.execute_payload(
            payload, on_step_update=self.on_step_update
        )
        self.print_result()

    async def handle_refine(self, feedback: str):
        if not self.last_result:
            print("Nothing to refine. Run a mission first.")
            return
        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        title = f"Refinement: {feedback[:30]}..."
        await self.handle_mission(objective, title)

    async def handle_mission(self, objective: str, title: str | None = None):
        if not title:
            title = f"Mission: {objective[:30]}..."

        payload = {
            "mission_id": self.active_mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(f"Executing: {title}")
        self.step_statuses = {}
        self.last_result = await self.service.execute_payload(
            payload, on_step_update=self.on_step_update
        )
        self.print_result()

    def print_result(self):
        print(f"\nStatus: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")
            for artifact in self.last_result.artifacts:
                # Make path relative to workspace if possible
                try:
                    rel_path = Path(artifact.path).relative_to(self.workspace_root)
                except ValueError:
                    rel_path = artifact.path
                print(f"  - {artifact.title}: {rel_path}")


async def run_shell(args: argparse.Namespace):
    shell = InteractiveShell(args.workspace_root, args.workspace_id, args.mode)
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
    if payload:
        print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
