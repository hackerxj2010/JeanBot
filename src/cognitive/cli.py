from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence

from .executor import MissionRunResult
from .service import MissionExecutorService


class InteractiveShell:
    def __init__(self, workspace_root: str, workspace_id: str, mode: str):
        self.workspace_root = Path(workspace_root)
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(workspace_root=workspace_root, mode=mode)
        self.last_result: MissionRunResult | None = None
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        self.history: list[str] = []
        self._load_session()

    def _session_path(self) -> Path:
        return self.workspace_root / ".jeanbot" / "shell-session.json"

    def _load_session(self):
        path = self._session_path()
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                self.history = data.get("command_history", [])
                self.mission_id = data.get("last_mission_id", self.mission_id)
            except Exception as e:
                print(f"Warning: Failed to load session: {e}")

    def _save_session(self):
        path = self._session_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "command_history": self.history[-100:],  # Keep last 100 commands
            "last_mission_id": self.mission_id,
            "updated_at": uuid.uuid1().hex,  # Just for change detection
        }
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    async def run(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            pass

        print(f"\033[96m\033[1mJeanBot interactive shell ({self.mode} mode)\033[0m")
        print(f"Workspace: {self.workspace_root} ({self.workspace_id})")
        print("Type 'exit' or 'quit' to end session. Type 'help' for commands.")

        while True:
            try:
                line = input("\n\033[96mjeanbot>\033[0m ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    break

                self.history.append(line)
                self._save_session()
                await self.handle_command(line)

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    async def handle_command(self, line: str):
        cmd_lower = line.lower()

        if cmd_lower == "help":
            self.do_help()
        elif cmd_lower == "history":
            self.do_history()
        elif cmd_lower == "status":
            self.do_status()
        elif cmd_lower == "plan":
            self.do_plan()
        elif cmd_lower == "artifacts":
            self.do_artifacts()
        elif cmd_lower == "resume":
            self.do_resume()
        elif cmd_lower.startswith("view "):
            self.do_view(line[5:].strip())
        elif cmd_lower.startswith("refine "):
            await self.do_refine(line[7:].strip())
        else:
            await self.execute_mission(line)

    def do_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show current mission progress")
        print("  plan              Show mission plan steps")
        print("  artifacts         List mission artifacts")
        print("  view <path>       View artifact content")
        print("  resume            Resume last mission")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def do_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def do_status(self):
        if not self.last_result:
            print("No active mission result.")
            return
        status_color = "\033[92m" if self.last_result.status == "completed" else "\033[93m"
        print(f"\033[1mMission: {self.mission_id}\033[0m")
        print(f"Status: {status_color}{self.last_result.status}\033[0m")
        print(f"Metrics: {self.last_result.metrics}")
        print(f"Gaps: {len(self.last_result.gaps)}")
        for gap in self.last_result.gaps:
            print(f"  - {gap}")

    def do_plan(self):
        if not self.last_result or not self.last_result.step_reports:
            print("No mission plan available.")
            return
        print(f"\033[1mPlan Steps ({len(self.last_result.step_reports)}):\033[0m")
        for report in self.last_result.step_reports:
            diag = report.diagnostics
            score = diag.overall_score if diag else 0.0
            status = "\033[92m✓\033[0m" if score >= 0.8 else "\033[91m✗\033[0m"
            print(f"  {status} {report.step_id:20} score={score:.2f} attempts={report.attempts}")

    def do_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts produced.")
            return
        print(f"Artifacts ({len(self.last_result.artifacts)}):")
        for artifact in self.last_result.artifacts:
            icon = "📄"
            if artifact.kind == "report":
                icon = "📄"
            elif artifact.kind == "log":
                icon = "📝"
            elif artifact.kind == "data":
                icon = "📦"
            print(f"  {icon} {artifact.title:20} {artifact.path}")

    def do_view(self, path_str: str):
        try:
            target_path = Path(path_str).resolve()
            # Simple traversal protection
            if not target_path.is_relative_to(self.workspace_root.resolve()):
                print(f"Error: Path {path_str} is outside of workspace root.")
                return

            if not target_path.exists():
                print(f"Error: File {path_str} does not exist.")
                return

            if not target_path.is_file():
                print(f"Error: Path {path_str} is not a file.")
                return

            print(f"\n--- Content: {path_str} ---\n")
            print(target_path.read_text(encoding="utf-8"))
            print("\n--- End of Content ---\n")
        except Exception as e:
            print(f"Error reading file: {e}")

    def do_resume(self):
        if self.last_result:
            print(f"Mission {self.mission_id} is already in memory.")
            return

        result = self.service.load_mission_result(self.mission_id)
        if result:
            self.last_result = result
            print(f"Resumed mission {self.mission_id} from state.")
            self.do_status()
        else:
            print(f"Could not find state for mission {self.mission_id}.")

    async def do_refine(self, feedback: str):
        if not self.last_result:
            print("Nothing to refine. Run a mission first.")
            return

        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        title = f"Refinement: {feedback[:30]}..."
        await self.execute_mission(objective, title)

    async def execute_mission(self, objective: str, title: str | None = None):
        if not title:
            title = f"Mission: {objective[:30]}..."

        payload = {
            "mission_id": self.mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(f"\033[93mExecuting: {title}\033[0m")
        self.last_result = await self.service.execute_payload(payload)

        status_color = "\033[92m" if self.last_result.status == "completed" else "\033[91m"
        print(f"\nStatus: {status_color}{self.last_result.status}\033[0m")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")
            for artifact in self.last_result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")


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
