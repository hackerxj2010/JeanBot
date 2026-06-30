from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from dataclasses import asdict
from datetime import datetime, timezone

from pathlib import Path
from typing import Sequence

from .service import MissionExecutorService, MissionRunResult


class InteractiveShell:
    def __init__(self, workspace_root: str, workspace_id: str, mode: str):
        self.workspace_root = Path(workspace_root)
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(workspace_root=str(self.workspace_root), mode=self.mode)
        self.last_result: MissionRunResult | None = None
        self.mission_id: str | None = None
        self.history: list[str] = []
        self.session_path = self.workspace_root / ".jeanbot" / "shell-session.json"

    def initialize(self):
        try:
            import readline
            self.load_session()
            for cmd in self.history:
                readline.add_history(cmd)
        except ImportError:
            pass

    def load_session(self):
        if not self.session_path.exists():
            return
        try:
            data = json.loads(self.session_path.read_text(encoding="utf-8"))
            self.history = data.get("command_history", [])
            self.mission_id = data.get("last_mission_id")
        except Exception:
            pass

    def save_session(self):
        self.session_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "command_history": self.history[-100:],
            "last_mission_id": self.mission_id,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        self.session_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    async def run(self):
        self.initialize()
        print(f"\033[1mJeanBot interactive shell\033[0m ({self.mode} mode)")
        print(f"Workspace: {self.workspace_root} ({self.workspace_id})")
        print("Type 'help' for commands, 'exit' to quit.")

        while True:
            try:
                line = input("\njeanbot> ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    break

                self.history.append(line)
                self.save_session()

                await self.handle_command(line)

            except EOFError:
                print("\nGoodbye!")
                break
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\n\033[91mError:\033[0m {e}")

    async def handle_command(self, line: str):
        parts = line.split(maxsplit=1)
        cmd = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""

        if cmd == "help":
            self.show_help()
        elif cmd == "history":
            self.show_history()
        elif cmd == "status":
            self.show_status()
        elif cmd == "plan":
            self.show_plan()
        elif cmd == "artifacts":
            self.show_artifacts()
        elif cmd == "view":
            await self.view_artifact(args)
        elif cmd == "resume":
            await self.resume_mission()
        elif cmd == "refine":
            await self.handle_mission(f"Refine: {args}", is_refinement=True)
        else:
            await self.handle_mission(line)

    def show_help(self):
        print("\033[1mAvailable Commands:\033[0m")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show status of the last mission")
        print("  plan              Show the plan of the last mission")
        print("  artifacts         List artifacts from the last mission")
        print("  view <path>       View content of an artifact")
        print("  resume            Resume the last mission")
        print("  refine <feedback> Refine the last mission result")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a new mission")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def show_status(self):
        if not self.last_result:
            print("No active mission session. Run a mission first.")
            return
        status_color = "\033[92m" if self.last_result.status == "completed" else "\033[91m"
        print(f"\033[1mStatus:\033[0m {status_color}{self.last_result.status}\033[0m")
        print(f"\033[1mSummary:\033[0m {self.last_result.verification_summary}")
        print(f"\033[1mMetrics:\033[0m {json.dumps(self.last_result.metrics, indent=2)}")

    def show_plan(self):
        if not self.last_result:
            print("No active mission session.")
            return
        print(f"\033[1mMission Plan:\033[0m \033[94m{self.last_result.mission_id}\033[0m")
        for report in self.last_result.step_reports:
            success = report.diagnostics and report.diagnostics.failure_class == "none"
            status_icon = "\033[92m✓\033[0m" if success else "\033[91m✗\033[0m"
            print(f"  {status_icon} \033[1m{report.step_id}\033[0m: {report.summary}")

    def show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found for the last mission.")
            return
        print(f"\033[1mArtifacts ({len(self.last_result.artifacts)}):\033[0m")
        for artifact in self.last_result.artifacts:
            icon = "📄" if artifact.kind == "report" else "📝" if artifact.kind == "log" else "📦"
            print(f"  {icon} {artifact.title} -> {artifact.path}")

    async def view_artifact(self, path_str: str):
        if not path_str:
            print("Usage: view <path>")
            return
        try:
            path = Path(path_str).resolve()
            root = self.workspace_root.resolve()
            # Basic path traversal protection: must be within workspace_root
            try:
                path.relative_to(root)
            except ValueError:
                if path != root:
                    print(f"Error: Access denied to {path_str}")
                    return

            if not path.exists():
                print(f"File not found: {path_str}")
                return

            content = path.read_text(encoding="utf-8")
            print(f"\n--- {path_str} ---\n")
            print(content)
            print(f"\n--- End of file ---")
        except Exception as e:
            print(f"Error reading file: {e}")

    async def resume_mission(self):
        if not self.mission_id:
            print("No mission to resume.")
            return

        print(f"Attempting to resume mission: \033[93m{self.mission_id}\033[0m")
        # In a real implementation, we would load the mission payload from disk
        # and call finalize_distributed_payload or similar.
        # For the local shell, we'll try to reconstruct from the last session if possible.
        mission_dir = self.workspace_root / ".jeanbot" / "missions" / self.mission_id
        payload_path = mission_dir / "mission-payload.json"

        if not payload_path.exists():
            print(f"Could not find mission payload at {payload_path}")
            return

        payload = json.loads(payload_path.read_text(encoding="utf-8"))
        self.last_result = await self.service.execute_payload(payload)
        print(f"Resumed mission status: {self.last_result.status}")

    async def handle_mission(self, objective: str, is_refinement: bool = False):
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        title = f"{'Refinement' if is_refinement else 'Mission'}: {objective[:30]}..."

        payload = {
            "mission_id": self.mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(f"Executing: \033[93m{title}\033[0m")
        self.last_result = await self.service.execute_payload(payload)
        self.save_session()

        status_color = "\033[92m" if self.last_result.status == "completed" else "\033[91m"
        print(f"\nStatus: {status_color}{self.last_result.status}\033[0m")
        print(f"Summary: {self.last_result.verification_summary}")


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
        shell = InteractiveShell(args.workspace_root, args.workspace_id, args.mode)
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
