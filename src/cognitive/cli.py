from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence

from .adapters import ensure_directory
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
        self.service = MissionExecutorService(workspace_root=workspace_root, mode=mode)
        self.workspace_root = workspace_root
        self.workspace_id = workspace_id
        self.mode = mode
        self.last_result = None
        self.last_mission_id = None
        self.history = []
        self.session_file = Path(workspace_root) / ".jeanbot" / "shell-session.json"

    async def initialize(self):
        if self.session_file.exists():
            try:
                data = json.loads(self.session_file.read_text(encoding="utf-8"))
                self.history = data.get("history", [])
                self.last_mission_id = data.get("last_mission_id")
                if self.last_mission_id:
                    self.last_result = self.service.reconstruct_run_result(self.last_mission_id)
            except Exception:
                pass

    def save_session(self):
        ensure_directory(self.session_file.parent)
        data = {
            "history": self.history,
            "last_mission_id": self.last_mission_id,
        }
        self.session_file.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _status_icon(self, status: str) -> str:
        if status == "completed": return "✅"
        if status == "running": return "🔄"
        if status == "failed": return "❌"
        return "⚪"

    def _artifact_icon(self, kind: str) -> str:
        if kind == "report": return "📄"
        if kind == "log": return "📝"
        return "📦"

    async def run(self):
        try:
            import readline
        except ImportError:
            pass

        await self.initialize()

        print(f"JeanBot interactive shell ({self.mode} mode)")
        print(f"Workspace: {self.workspace_root} ({self.workspace_id})")
        print("Type 'help' for commands.")

        while True:
            try:
                line = input("\njeanbot> ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    self.save_session()
                    break

                self.history.append(line)
                cmd = line.lower().split()[0]

                if cmd == "help":
                    self.print_help()
                elif cmd == "history":
                    self.print_history()
                elif cmd == "status":
                    self.print_status()
                elif cmd == "plan":
                    self.print_plan()
                elif cmd == "artifacts":
                    self.print_artifacts()
                elif cmd == "view":
                    await self.view_file(line[5:].strip())
                elif cmd == "resume":
                    await self.resume_mission(line[7:].strip())
                elif line.lower().startswith("refine "):
                    await self.execute_mission(line[7:].strip(), refine=True)
                else:
                    await self.execute_mission(line)

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    def print_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show status of the last mission")
        print("  plan              Show the plan for the last mission")
        print("  artifacts         List artifacts from the last mission")
        print("  view <path>       View content of an artifact or workspace file")
        print("  resume <id>       Resume a mission by ID")
        print("  refine <feedback> Refine the last mission result with feedback")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a new mission")

    def print_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def print_status(self):
        if not self.last_result:
            print("No mission data available.")
            return
        icon = self._status_icon(self.last_result.status)
        print(f"{icon} Mission: {self.last_mission_id}")
        print(f"Status: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.metrics:
            m = self.last_result.metrics
            print(f"Metrics: {m.get('completed_steps', 0)}/{m.get('total_steps', 0)} steps, {m.get('total_artifacts', 0)} artifacts")

    def print_plan(self):
        if not self.last_mission_id:
            print("No mission data available.")
            return
        payload = self.service.get_mission_payload(self.last_mission_id)
        if not payload or "steps" not in payload:
            print("Plan not found.")
            return
        print(f"Plan for {self.last_mission_id}:")
        for step in payload["steps"]:
            icon = self._status_icon(step.get("status", "pending"))
            print(f"  {icon} {step['id']}: {step['title']}")

    def print_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found.")
            return
        print(f"Artifacts for {self.last_mission_id}:")
        for a in self.last_result.artifacts:
            icon = self._artifact_icon(a.kind)
            print(f"  {icon} {a.title} ({a.kind}): {a.path}")

    async def view_file(self, file_path: str):
        if not file_path:
            print("Usage: view <path>")
            return

        path = Path(self.workspace_root) / file_path
        try:
            # Basic security check to stay within workspace
            resolved = path.resolve()
            if not str(resolved).startswith(str(Path(self.workspace_root).resolve())):
                print("Error: Access denied (outside workspace)")
                return

            if not resolved.exists():
                print(f"Error: File not found: {file_path}")
                return

            if resolved.is_dir():
                print(f"Directory: {file_path}")
                for item in resolved.iterdir():
                    print(f"  {'📁' if item.is_dir() else '📄'} {item.name}")
                return

            content = resolved.read_bytes()
            if b"\0" in content[:1024]:
                print(f"Binary file: {file_path} ({len(content)} bytes)")
            else:
                print(f"--- {file_path} ---")
                print(content.decode("utf-8", errors="replace"))
                print("--- END ---")
        except Exception as e:
            print(f"Error reading file: {e}")

    async def resume_mission(self, mission_id: str):
        if not mission_id:
            print("Usage: resume <mission_id>")
            return
        payload = self.service.get_mission_payload(mission_id)
        if not payload:
            print(f"Error: Mission {mission_id} not found.")
            return

        print(f"Resuming mission: {payload.get('title', mission_id)}")
        self.last_mission_id = mission_id
        self.last_result = await self.service.execute_payload(payload)
        self.print_status()
        self.save_session()

    async def execute_mission(self, objective: str, refine: bool = False):
        if refine:
            if not self.last_result:
                print("Nothing to refine. Run a mission first.")
                return
            full_objective = (
                f"Refine previous mission results based on: {objective}\n"
                f"Previous summary: {self.last_result.verification_summary}"
            )
            title = f"Refinement: {objective[:30]}..."
        else:
            full_objective = objective
            title = f"Mission: {objective[:30]}..."

        mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        payload = {
            "mission_id": mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": full_objective,
            "mode": self.mode,
        }

        print(f"Executing: {title} ({mission_id})")
        self.last_mission_id = mission_id
        self.last_result = await self.service.execute_payload(payload)
        self.print_status()
        self.save_session()


async def run_shell(args: argparse.Namespace):
    shell = InteractiveShell(
        workspace_root=args.workspace_root,
        workspace_id=args.workspace_id,
        mode=args.mode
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
