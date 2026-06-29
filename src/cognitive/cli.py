from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from .service import MissionExecutorService


class InteractiveShell:
    def __init__(self, workspace_root: str, workspace_id: str, mode: str):
        self.workspace_root = Path(workspace_root)
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(workspace_root=workspace_root, mode=mode)
        self.last_result = None
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        self.history: list[str] = []
        self.session_path = self.workspace_root / ".jeanbot" / "shell-session.json"

    def initialize(self):
        self.load_session()
        try:
            import readline
            for cmd in self.history:
                readline.add_history(cmd)
        except ImportError:
            pass

    def save_session(self):
        try:
            self.session_path.parent.mkdir(parents=True, exist_ok=True)
            session_data = {
                "mission_id": self.mission_id,
                "history": self.history,
                "workspace_id": self.workspace_id,
                "mode": self.mode,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            self.session_path.write_text(json.dumps(session_data, indent=2), encoding="utf-8")
        except Exception as e:
            print(f"Warning: Could not save session: {e}")

    def load_session(self):
        if not self.session_path.exists():
            return
        try:
            data = json.loads(self.session_path.read_text(encoding="utf-8"))
            self.mission_id = data.get("mission_id", self.mission_id)
            self.history = data.get("history", [])
            # We don't restore last_result as it is complex to serialize/deserialize fully
            # and it is mostly for current session context.
        except Exception as e:
            print(f"Warning: Could not load session: {e}")

    async def run(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            pass

        self.initialize()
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

                await self.handle_command(line)
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except EOFError:
                print("\nExiting...")
                break
            except Exception as e:
                print(f"\nError: {e}")

    async def handle_command(self, line: str):
        self.history.append(line)
        self.save_session()

        if line.lower() == "help":
            self.show_help()
        elif line.lower() == "history":
            self.show_history()
        elif line.lower() == "status":
            self.show_status()
        elif line.lower() == "plan":
            self.show_plan()
        elif line.lower() == "artifacts":
            self.show_artifacts()
        elif line.lower().startswith("view "):
            self.handle_view(line[5:].strip())
        elif line.lower() == "resume":
            self.load_session()
            print("Session resumed.")
        elif line.lower().startswith("refine "):
            await self.handle_refinement(line[7:].strip())
        else:
            await self.handle_mission(line)

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show current mission status")
        print("  plan              Show current mission plan")
        print("  artifacts         List mission artifacts")
        print("  view <path>       View artifact content")
        print("  resume            Resume session from disk")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    async def handle_refinement(self, feedback: str):
        if not self.last_result:
            print("Nothing to refine. Run a mission first.")
            return

        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        title = f"Refinement: {feedback[:30]}..."
        await self.execute_mission(title, objective)

    async def handle_mission(self, objective: str):
        title = f"Mission: {objective[:30]}..."
        await self.execute_mission(title, objective)

    async def execute_mission(self, title: str, objective: str):
        payload = {
            "mission_id": self.mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(f"Executing: {title}")
        self.last_result = await self.service.execute_payload(payload)
        self.show_status()

    def show_status(self):
        if not self.last_result:
            print("\nNo active mission.")
            return

        status = self.last_result.status
        status_color = "\033[92m" if status == "completed" else "\033[93m"
        reset = "\033[0m"

        print(f"\n\033[1mMISSION STATUS\033[0m")
        print(f"  Status:    {status_color}{status}{reset}")
        print(f"  Summary:   {self.last_result.verification_summary}")

        if self.last_result.metrics:
            m = self.last_result.metrics
            print(f"  Progress:  {m.get('completed_steps', 0)}/{m.get('total_steps', 0)} steps")
            print(f"  Artifacts: {m.get('total_artifacts', 0)} generated")

    def show_plan(self):
        if not self.last_result or not hasattr(self.last_result, "step_reports"):
            print("\nNo active mission plan.")
            return

        print(f"\n\033[1mMISSION PLAN\033[0m")
        for report in self.last_result.step_reports:
            status_icon = "\033[92m✓\033[0m" if report.diagnostics and report.diagnostics.failure_class == "none" else "\033[91m✗\033[0m"
            print(f"  {status_icon} {report.step_id:15} | {report.summary[:100]}...")

    def show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("\nNo artifacts found.")
            return

        print(f"\n\033[1mARTIFACTS\033[0m ({len(self.last_result.artifacts)})")
        for artifact in self.last_result.artifacts:
            icon = "📄" if artifact.kind == "report" else "📝" if artifact.kind == "log" else "📦"
            print(f"  {icon} {artifact.title:25} | {artifact.path}")

    def handle_view(self, path_str: str):
        if not path_str:
            print("Usage: view <path>")
            return

        try:
            target_path = Path(path_str).resolve()
            # Safety check: ensure path is within workspace_root
            if not target_path.is_relative_to(self.workspace_root.resolve()):
                print(f"Error: Access denied to {path_str}")
                return

            if not target_path.exists():
                print(f"Error: File not found: {path_str}")
                return

            print(f"\n--- {target_path.name} ---")
            print(target_path.read_text(encoding="utf-8"))
            print("--- End of file ---")
        except Exception as e:
            print(f"Error reading file: {e}")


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


async def run_command(args: argparse.Namespace) -> dict:
    if args.command == "write-template":
        service = MissionExecutorService(workspace_root=".")
        path = service.write_payload_template(args.output)
        return {"command": "write-template", "output": str(Path(path))}

    if args.command == "shell":
        shell = InteractiveShell(
            workspace_root=args.workspace_root,
            workspace_id=args.workspace_id,
            mode=args.mode,
        )
        await shell.run()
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
