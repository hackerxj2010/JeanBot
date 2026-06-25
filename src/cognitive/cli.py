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
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.service = MissionExecutorService(workspace_root=args.workspace_root, mode=args.mode)
        self.last_result = None
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        self.history: list[str] = []

    def _session_path(self) -> Path:
        return Path(self.args.workspace_root) / ".jeanbot" / "shell-session.json"

    async def initialize(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            readline = None

        session_path = self._session_path()
        if session_path.exists():
            try:
                data = json.loads(session_path.read_text(encoding="utf-8"))
                self.history = data.get("history", [])
                self.mission_id = data.get("last_mission_id") or self.mission_id

                # Reconstruct last result if mission_id exists
                if self.mission_id:
                    self.last_result = self.service.reconstruct_run_result(self.mission_id)

                if readline:
                    for cmd in self.history:
                        readline.add_history(cmd)
            except Exception as e:
                print(f"Warning: Failed to load session: {e}")

    def save_session(self):
        try:
            from datetime import datetime, timezone
            session_path = self._session_path()
            session_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "history": self.history,
                "last_mission_id": self.mission_id,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            session_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception as e:
            print(f"Warning: Failed to save session: {e}")

    async def run(self):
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

                await self.handle_command(line)

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    async def handle_command(self, line: str):
        self.history.append(line)
        self.save_session()
        parts = line.split(maxsplit=1)
        if not parts:
            return
        cmd = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""

        if cmd == "help":
            self.show_help()
        elif cmd == "history":
            self.show_history()
        elif cmd == "status":
            await self.show_status()
        elif cmd == "artifacts":
            self.show_artifacts()
        elif cmd == "view":
            self.view_artifact(args)
        elif cmd == "refine":
            await self.handle_refine(args)
        else:
            await self.handle_mission(line)

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show current mission status")
        print("  artifacts         List mission artifacts")
        print("  view <path>       View artifact content")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    async def show_status(self):
        if not self.mission_id:
            print("No active mission.")
            return

        payload = self.service.get_mission_payload(self.mission_id)
        if not payload:
            print(f"Mission {self.mission_id} not found.")
            return

        print(f"\nMission: {payload['title']}")
        print(f"ID: {payload['id']}")
        print(f"Objective: {payload['objective']}")
        print(f"Status: {self.last_result.status if self.last_result else 'pending'}")

        steps = payload.get("steps", [])
        if steps:
            print("\nSteps:")
            for s in steps:
                status_icon = "✓" if s.get("status") == "completed" else "○"
                print(f"  {status_icon} {s['id']}: {s['title']} ({s.get('status', 'pending')})")

        if self.last_result:
            print(f"\nLast Verification: {self.last_result.verification_summary}")

    def show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found.")
            return

        print(f"\nArtifacts for {self.mission_id}:")
        for a in self.last_result.artifacts:
            icon = "📄" if a.kind == "report" else "📝" if a.kind == "log" else "📦"
            print(f"  {icon} {a.title}")
            print(f"     Path: {a.path}")

    def view_artifact(self, path: str):
        if not path:
            print("Usage: view <path>")
            return

        workspace_root = Path(self.args.workspace_root).resolve()
        p = Path(path)

        # 1. Check if it's an artifact name/partial path
        found_in_artifacts = False
        if self.last_result:
            for a in self.last_result.artifacts:
                if path == a.title or path in a.path:
                    p = Path(a.path).resolve()
                    found_in_artifacts = True
                    break

        # 2. If not found in artifacts, try relative to workspace root
        if not found_in_artifacts:
            p = (workspace_root / path).resolve()

        # 3. Security: Prevent directory traversal
        try:
            p.relative_to(workspace_root)
        except ValueError:
            print(f"Access denied: {path} is outside of workspace.")
            return

        if not p.exists() or not p.is_file():
            print(f"File not found: {path}")
            return

        try:
            # Simple binary check
            with open(p, "rb") as f:
                chunk = f.read(1024)
                if b"\0" in chunk:
                    print(f"Cannot view binary file: {p}")
                    return

            print(f"\n--- Content: {p.relative_to(workspace_root)} ---")
            print(p.read_text(encoding="utf-8"))
            print("--- End of Content ---")
        except Exception as e:
            print(f"Error reading file: {e}")

    async def handle_refine(self, feedback: str):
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
        # Generate a new mission ID for new objectives
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        title = f"Mission: {objective[:30]}..."
        await self.execute_mission(title, objective)

    async def execute_mission(self, title: str, objective: str):
        payload = {
            "mission_id": self.mission_id,
            "workspace_id": self.args.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.args.mode,
        }

        print(f"Executing: {title}")
        self.last_result = await self.service.execute_payload(payload)

        print(f"\nStatus: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")
            for artifact in self.last_result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")


async def run_command(args: argparse.Namespace) -> dict:
    if args.command == "write-template":
        service = MissionExecutorService(workspace_root=".")
        path = service.write_payload_template(args.output)
        return {"command": "write-template", "output": str(Path(path))}

    if args.command == "shell":
        shell = InteractiveShell(args)
        await shell.initialize()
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
