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
        self.history: list[str] = []
        self.last_result = None
        self.last_mission_id = None
        self.session_path = Path(args.workspace_root) / ".jeanbot" / "shell-session.json"

    async def initialize(self):
        if self.session_path.exists():
            try:
                data = json.loads(self.session_path.read_text(encoding="utf-8"))
                self.history = data.get("history", [])
                self.last_mission_id = data.get("last_mission_id")
                if self.last_mission_id:
                    self.last_result = await self.service.reconstruct_run_result(self.last_mission_id)
            except Exception as e:
                print(f"Warning: could not load session: {e}")

    def save_session(self):
        self.session_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "history": self.history,
            "last_mission_id": self.last_mission_id,
        }
        self.session_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _print_status(self, status: str):
        icon = "🔄" if status == "running" else "✅" if status == "completed" else "❌"
        print(f"Status: {icon} {status}")

    async def run(self):
        try:
            import readline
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
                self.save_session()

                if line.lower() == "help":
                    self.show_help()
                    continue

                if line.lower() == "history":
                    for i, cmd in enumerate(self.history, 1):
                        print(f"  {i:3}  {cmd}")
                    continue

                if line.lower() == "status":
                    if self.last_result:
                        self._print_status(self.last_result.status)
                        print(f"Mission ID: {self.last_result.mission_id}")
                        print(f"Summary: {self.last_result.verification_summary}")
                    else:
                        print("No active mission.")
                    continue

                if line.lower() == "plan":
                    if self.last_result:
                        for report in self.last_result.step_reports:
                            status_icon = "✅" if report.diagnostics and report.diagnostics.failure_class == "none" else "❌"
                            print(f"  {status_icon} {report.step_id}: {report.summary}")
                    else:
                        print("No plan available.")
                    continue

                if line.lower() == "artifacts":
                    if self.last_result and self.last_result.artifacts:
                        for art in self.last_result.artifacts:
                            icon = "📄" if art.kind == "report" else "📝" if art.kind == "log" else "📦"
                            rel_path = Path(art.path).relative_to(self.args.workspace_root)
                            print(f"  {icon} {art.title}: {rel_path}")
                    else:
                        print("No artifacts found.")
                    continue

                if line.lower().startswith("view "):
                    path_str = line[5:].strip()
                    self.view_file(path_str)
                    continue

                if line.lower() == "resume":
                    if self.last_mission_id:
                        print(f"Resuming mission: {self.last_mission_id}")
                        payload = self.service.get_mission_payload(self.last_mission_id)
                        if payload:
                            self.last_result = await self.service.execute_payload(payload)
                            self._print_status(self.last_result.status)
                            print(f"Summary: {self.last_result.verification_summary}")
                        else:
                            print("Mission payload not found.")
                    else:
                        print("No mission to resume.")
                    continue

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

                self.last_mission_id = f"shell-{uuid.uuid4().hex[:8]}"
                payload = {
                    "mission_id": self.last_mission_id,
                    "workspace_id": self.args.workspace_id,
                    "title": title,
                    "objective": objective,
                    "mode": self.args.mode,
                }

                print(f"Executing: {title}")
                self.last_result = await self.service.execute_payload(payload)
                self.save_session()

                self._print_status(self.last_result.status)
                print(f"Summary: {self.last_result.verification_summary}")

            except EOFError:
                break
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show status of the last mission")
        print("  plan              Show the execution plan and step results")
        print("  artifacts         List generated artifacts")
        print("  view <path>       View an artifact or workspace file")
        print("  resume            Resume the last mission")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def view_file(self, path_str: str):
        try:
            path = Path(self.args.workspace_root) / path_str
            resolved = path.resolve()
            root_resolved = Path(self.args.workspace_root).resolve()

            # Basic path traversal protection
            try:
                resolved.relative_to(root_resolved)
            except ValueError:
                print(f"Access denied: {path_str} is outside workspace.")
                return

            if not resolved.exists():
                print(f"File not found: {path_str}")
                return

            if resolved.is_dir():
                print(f"Contents of {path_str}/:")
                for item in sorted(resolved.iterdir()):
                    suffix = "/" if item.is_dir() else ""
                    print(f"  {item.name}{suffix}")
            else:
                content = resolved.read_bytes()
                if b"\x00" in content[:1024]:
                    print(f"Cannot view binary file: {path_str}")
                else:
                    print(f"--- {path_str} ---")
                    print(content.decode("utf-8", errors="replace"))
                    print(f"--- End of {path_str} ---")
        except Exception as e:
            print(f"Error viewing file: {e}")


async def run_shell(args: argparse.Namespace):
    shell = InteractiveShell(args)
    await shell.initialize()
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
