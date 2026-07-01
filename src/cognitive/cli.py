from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from datetime import datetime, timezone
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
        self.last_result: Any = None
        self.history: list[str] = []
        self.mission_id: str = f"shell-{uuid.uuid4().hex[:8]}"
        self.session_path = Path(args.workspace_root) / ".jeanbot" / "shell-session.json"
        self._load_session()

    def _load_session(self):
        if self.session_path.exists():
            try:
                data = json.loads(self.session_path.read_text(encoding="utf-8"))
                self.history = data.get("command_history", [])
                self.mission_id = data.get("last_mission_id", self.mission_id)
            except Exception:
                pass

    def _save_session(self):
        try:
            self.session_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "last_mission_id": self.mission_id,
                "command_history": self.history,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            self.session_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _print_help(self):
        print("\033[1mCommands:\033[0m")
        print("  help              Show this help")
        print("  status            Show current mission status")
        print("  plan              Show current mission plan")
        print("  artifacts         Show mission artifacts")
        print("  history           Show command history")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    async def run(self):
        try:
            import readline
        except ImportError:
            pass

        print(f"\033[92mJeanBot interactive shell\033[0m ({self.args.mode} mode)")
        print(f"Workspace: {self.args.workspace_root} ({self.args.workspace_id})")
        print("Type 'help' for commands.")

        while True:
            try:
                line = input("\njeanbot> ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    break

                if line.lower() == "help":
                    self._print_help()
                    continue

                if line.lower() == "history":
                    for i, cmd in enumerate(self.history, 1):
                        print(f"  {i:3}  {cmd}")
                    continue

                if line.lower() == "status":
                    if not self.last_result:
                        print("No active mission status.")
                        continue
                    print(f"\033[1mStatus for {self.last_result.mission_id}:\033[0m")
                    print(f"Status: {self.last_result.status}")
                    completed = len([r for r in self.last_result.step_reports if r.diagnostics and r.diagnostics.failure_class == "none"])
                    total = len(self.last_result.step_reports)
                    print(f"Progress: {completed}/{total} steps passed")
                    for report in self.last_result.step_reports:
                        icon = "\033[92m✓\033[0m" if report.diagnostics and report.diagnostics.failure_class == "none" else "\033[91m✗\033[0m"
                        print(f"  {icon} {report.step_id}: {report.summary}")
                    continue

                if line.lower() == "plan":
                    if not self.last_result:
                        print("No active mission plan.")
                        continue
                    print(f"\033[1mPlan for {self.last_result.mission_id}:\033[0m")
                    for report in self.last_result.step_reports:
                        print(f"  - {report.step_id}: {report.summary}")
                    continue

                if line.lower() == "artifacts":
                    if not self.last_result or not self.last_result.artifacts:
                        print("No artifacts found.")
                        continue
                    print(f"\033[1mArtifacts for {self.last_result.mission_id}:\033[0m")
                    for artifact in self.last_result.artifacts:
                        icon = "📄" if artifact.kind == "report" else "📝" if "log" in artifact.kind else "📦"
                        print(f"  {icon} {artifact.title}: {artifact.path}")
                    continue

                self.history.append(line)
                if line.lower().startswith("refine "):
                    if not self.last_result:
                        print("Nothing to refine. Run a mission first.")
                        continue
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
                    "workspace_id": self.args.workspace_id,
                    "title": title,
                    "objective": objective,
                    "mode": self.args.mode,
                }

                print(f"Executing: \033[93m{title}\033[0m")
                self.last_result = await self.service.execute_payload(payload)
                self._save_session()

                print(f"\nStatus: {self.last_result.status}")
                print(f"Summary: {self.last_result.verification_summary}")
                if self.last_result.artifacts:
                    print(f"Artifacts: {len(self.last_result.artifacts)}")
                    for artifact in self.last_result.artifacts[:3]:
                        print(f"  - {artifact.title}")

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")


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
