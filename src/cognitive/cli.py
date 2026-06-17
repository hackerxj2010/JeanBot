from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence

from .executor import utc_now_iso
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
    ICON_RUNNING = "🔄"
    ICON_COMPLETED = "✅"
    ICON_FAILED = "❌"
    ICON_PENDING = "⏳"

    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.service = MissionExecutorService(workspace_root=args.workspace_root, mode=args.mode)
        self.last_result = None
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        self.history: list[str] = []
        self._setup_readline()
        self._load_session()

    def _setup_readline(self):
        try:
            import readline
            # Optional: load history from file if we want it to persist across shell restarts
        except ImportError:
            pass

    def _load_session(self):
        # We can store session state in the workspace to allow resumption across restarts
        session_path = Path(self.args.workspace_root) / ".jeanbot" / "shell-session.json"
        if session_path.exists():
            try:
                data = json.loads(session_path.read_text(encoding="utf-8"))
                self.mission_id = data.get("mission_id", self.mission_id)
                self.history = data.get("history", self.history)
                # If there was an active mission, we could try to reload its last result
                if self.mission_id:
                    try:
                        payload = self.service.get_mission_payload(self.mission_id)
                        # We don't execute it, just populate last_result if possible
                        # This is a bit tricky as last_result is a MissionRunResult
                        # but get_mission_payload returns a payload.
                        # For now, let's just keep the mission_id.
                    except Exception:
                        pass
            except Exception:
                pass

    def _save_session(self):
        session_dir = Path(self.args.workspace_root) / ".jeanbot"
        session_dir.mkdir(parents=True, exist_ok=True)
        session_path = session_dir / "shell-session.json"
        try:
            data = {
                "mission_id": self.mission_id,
                "history": self.history[-100:], # Keep last 100
                "last_run": utc_now_iso(),
            }
            session_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    async def run(self):
        print(f"JeanBot interactive shell ({self.args.mode} mode)")
        print(f"Workspace: {self.args.workspace_root} ({self.args.workspace_id})")
        print("Type 'exit' or 'quit' to end session. Type 'help' for commands.")

        while True:
            try:
                prompt = f"\njeanbot [{self.mission_id}]> " if self.mission_id else "\njeanbot> "
                line = input(prompt).strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    break

                self.history.append(line)
                self._save_session()

                if await self.handle_command(line):
                    continue

                await self.execute_mission(line)

            except EOFError:
                print("\nExiting shell.")
                break
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    async def handle_command(self, line: str) -> bool:
        cmd = line.lower()
        if cmd == "help":
            self.show_help()
            return True
        if cmd == "history":
            self.show_history()
            return True
        if cmd == "status":
            self.show_status()
            return True
        if cmd == "plan":
            self.show_plan()
            return True
        if cmd == "artifacts":
            self.show_artifacts()
            return True
        if cmd.startswith("view "):
            self.view_artifact(line[5:].strip())
            return True
        if cmd.startswith("resume "):
            await self.resume_mission(line[7:].strip())
            return True
        if cmd.startswith("refine "):
            await self.refine_mission(line[7:].strip())
            return True
        return False

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show current mission status")
        print("  plan              Show mission plan")
        print("  artifacts         Show mission artifacts")
        print("  view <path>       View artifact content")
        print("  resume <id>       Resume a previous mission")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def show_status(self):
        if not self.last_result:
            print("No active mission.")
            return

        status_icon = self.ICON_COMPLETED if self.last_result.status == "completed" else self.ICON_FAILED
        print(f"Mission: {self.last_result.mission_id}")
        print(f"Status: {status_icon} {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        print(f"Steps: {len(self.last_result.step_reports)}")
        print(f"Artifacts: {len(self.last_result.artifacts)}")

    def show_plan(self):
        if not self.last_result:
            print("No active mission.")
            return

        print(f"Plan for mission: {self.last_result.mission_id}")
        # The result doesn't have the full plan steps, but it has step_reports.
        # If we want the full plan, we might need to store it or reload it.
        # For now, let's show the reports we have.
        for report in self.last_result.step_reports:
            diag = report.diagnostics
            icon = self.ICON_COMPLETED if diag and diag.failure_class == "none" else self.ICON_FAILED
            print(f"  {icon} {report.step_id}: {report.summary}")

    def show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found.")
            return

        print(f"Artifacts for mission: {self.last_result.mission_id}")
        for artifact in self.last_result.artifacts:
            kind_icon = "📄" if artifact.kind == "report" else "📝" if artifact.kind == "log" else "📦"
            print(f"  {kind_icon} {artifact.title}: {artifact.path}")

    def view_artifact(self, path: str):
        artifact_path = Path(path)
        if not artifact_path.is_absolute():
            # Try relative to workspace or current dir
            ws_path = Path(self.args.workspace_root) / path
            if ws_path.exists():
                artifact_path = ws_path

        if not artifact_path.exists():
            print(f"Artifact not found: {path}")
            return

        try:
            # Simple check for binary files
            with open(artifact_path, "rb") as f:
                chunk = f.read(8000)
                if b"\0" in chunk:
                    print(f"File {path} appears to be binary. Cannot display.")
                    return

            print(f"\n--- Content of {path} ---")
            print(artifact_path.read_text(encoding="utf-8"))
            print("--- End of content ---")
        except Exception as e:
            print(f"Error reading artifact: {e}")

    async def resume_mission(self, mission_id: str):
        print(f"Resuming mission: {mission_id}")
        try:
            payload = self.service.get_mission_payload(mission_id)
            # Override mode if needed
            payload["mode"] = self.args.mode
            self.last_result = await self.service.execute_payload(payload)
            self.mission_id = mission_id
            self.show_result(self.last_result)
        except Exception as e:
            print(f"Error resuming mission: {e}")

    async def execute_mission(self, objective: str, mission_id: str | None = None):
        title = f"Mission: {objective[:30]}..."
        payload = {
            "mission_id": mission_id or self.mission_id,
            "workspace_id": self.args.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.args.mode,
        }

        print(f"Executing: {title}")
        self.last_result = await self.service.execute_payload(payload)
        self.show_result(self.last_result)

    async def refine_mission(self, feedback: str):
        if not self.last_result:
            print("Nothing to refine. Run a mission first.")
            return

        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        await self.execute_mission(objective, self.mission_id)

    def show_result(self, result):
        print(f"\nStatus: {result.status}")
        print(f"Summary: {result.verification_summary}")
        if result.artifacts:
            print(f"Artifacts: {len(result.artifacts)}")
            for artifact in result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")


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
