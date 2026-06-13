from __future__ import annotations

import argparse
import asyncio
import json
import os
import uuid
from pathlib import Path
from typing import Any, Sequence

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
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.service = MissionExecutorService(workspace_root=args.workspace_root, mode=args.mode)
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        self.last_result = None
        self.history: list[str] = []
        self.active_steps: dict[str, dict[str, Any]] = {}

    def on_step_update(self, step_id: str, status: str, data: dict[str, Any]):
        self.active_steps[step_id] = {"status": status, **data}
        icon = {"running": "🔄", "completed": "✅", "failed": "❌"}.get(status, "⏳")
        title = data.get("title") or self.active_steps.get(step_id, {}).get("title", step_id)
        print(f"  {icon} {step_id}: {title} ({status})")

    async def run(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            pass

        print(f"JeanBot interactive shell ({self.args.mode} mode)")
        print(f"Workspace: {self.args.workspace_root} ({self.args.workspace_id})")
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
                elif cmd == "artifacts":
                    self.show_artifacts()
                elif cmd == "view":
                    if len(parts) < 2:
                        print("Usage: view <path>")
                    else:
                        self.view_file(parts[1])
                elif cmd == "resume":
                    if len(parts) < 2:
                        print("Usage: resume <mission_id>")
                    else:
                        await self.resume_mission(parts[1])
                elif cmd == "refine":
                    feedback = " ".join(parts[1:])
                    await self.execute_mission(feedback, is_refinement=True)
                else:
                    await self.execute_mission(line)

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show current mission progress")
        print("  artifacts         List produced artifacts")
        print("  view <path>       View file content (sandboxed)")
        print("  resume <id>       Resume an existing mission")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine last mission result")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def show_status(self):
        if not self.active_steps:
            print("No active mission.")
            return
        print(f"Mission ID: {self.mission_id}")
        for sid, info in sorted(self.active_steps.items()):
            icon = {"running": "🔄", "completed": "✅", "failed": "❌"}.get(info["status"], "⏳")
            print(f"  {icon} {sid}: {info.get('title', sid)} ({info['status']})")

    def show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts produced.")
            return
        print(f"Artifacts ({len(self.last_result.artifacts)}):")
        for art in self.last_result.artifacts:
            print(f"  - {art.title}: {art.path}")

    def view_file(self, file_path: str):
        root = Path(self.args.workspace_root).resolve()
        target = (root / file_path).resolve()

        if not str(target).startswith(str(root)):
            print(f"Error: Access denied. Path must be within {root}")
            return

        if not target.is_file():
            print(f"Error: Not a file or does not exist: {file_path}")
            return

        if target.stat().st_size > 1024 * 1024:
            print("Error: File exceeds 1MB limit.")
            return

        try:
            content = target.read_bytes()
            if b"\x00" in content[:8000]:
                print("Error: Binary file detected.")
                return
            print(content.decode("utf-8", errors="replace"))
        except Exception as e:
            print(f"Error reading file: {e}")

    async def resume_mission(self, mission_id: str):
        try:
            payload = self.service.get_mission_payload(mission_id)
            print(f"Resuming mission: {payload.get('title', mission_id)}")
            self.mission_id = mission_id
            self.active_steps = {}
            for step in payload.get("steps", []):
                if step.get("status") in ("completed", "failed"):
                    self.active_steps[step["id"]] = {"status": step["status"], "title": step["title"]}

            self.last_result = await self.service.execute_payload(
                payload, step_callback=self.on_step_update
            )
            print(f"\nStatus: {self.last_result.status}")
            print(f"Summary: {self.last_result.verification_summary}")
        except Exception as e:
            print(f"Error resuming mission: {e}")

    async def execute_mission(self, line: str, is_refinement: bool = False):
        if is_refinement:
            if not self.last_result:
                print("Nothing to refine. Run a mission first.")
                return
            objective = (
                f"Refine previous mission results based on: {line}\n"
                f"Previous summary: {self.last_result.verification_summary}"
            )
            title = f"Refinement: {line[:30]}..."
        else:
            objective = line
            title = f"Mission: {line[:30]}..."

        payload = {
            "mission_id": self.mission_id,
            "workspace_id": self.args.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.args.mode,
        }

        print(f"Executing: {title}")
        self.active_steps = {}
        self.last_result = await self.service.execute_payload(
            payload, step_callback=self.on_step_update
        )

        print(f"\nStatus: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")


async def run_shell(args: argparse.Namespace):
    shell = InteractiveShell(args)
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
