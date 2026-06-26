from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence

from .service import MissionExecutorService
from .executor import MissionRunResult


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
        self.workspace_root = Path(workspace_root).resolve()
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(workspace_root=str(self.workspace_root), mode=mode)
        self.session_path = self.workspace_root / ".jeanbot" / "shell-session.json"
        self.history: list[str] = []
        self.last_mission_id: str | None = None
        self.last_result: MissionRunResult | None = None

    def initialize(self):
        try:
            import readline
        except ImportError:
            pass
        else:
            if self.session_path.exists():
                try:
                    data = json.loads(self.session_path.read_text(encoding="utf-8"))
                    self.history = data.get("history", [])
                    self.last_mission_id = data.get("last_mission_id")
                    for cmd in self.history:
                        readline.add_history(cmd)

                    if self.last_mission_id:
                        try:
                            self.last_result = self.service.reconstruct_run_result(self.last_mission_id)
                        except Exception:
                            pass
                except Exception:
                    pass

    def save_session(self):
        self.session_path.parent.mkdir(parents=True, exist_ok=True)
        from datetime import datetime, timezone
        data = {
            "history": self.history,
            "last_mission_id": self.last_mission_id,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self.session_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    async def run(self):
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

                self.history.append(line)
                self.save_session()

                if await self.handle_command(line):
                    continue

                # Default to mission execution
                await self.handle_mission(line)

            except EOFError:
                print("\nExiting...")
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
            self.view_file(line[5:].strip())
            return True
        if cmd == "resume":
            await self.resume_mission()
            return True
        if cmd.startswith("refine "):
            await self.handle_mission(line)
            return True
        return False

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show status of the last mission")
        print("  plan              Show the plan of the last mission")
        print("  artifacts         List artifacts from the last mission")
        print("  view <path>       View content of an artifact or file")
        print("  resume            Resume/Re-run the last mission")
        print("  refine <feedback> Refine the last mission result with feedback")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a new mission")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def show_status(self):
        if not self.last_result:
            print("No mission has been run in this session.")
            return
        print(f"Last Mission ID: {self.last_result.mission_id}")
        print(f"Status: {self.last_result.status}")
        print(f"Execution Mode: {self.last_result.execution_mode}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.gaps:
            print("Gaps:")
            for gap in self.last_result.gaps:
                print(f"  - {gap}")

    def show_plan(self):
        if not self.last_mission_id:
            print("No mission has been run in this session.")
            return
        try:
            payload = self.service.get_mission_payload(self.last_mission_id)
            print(f"Plan for mission: {payload.get('title')}")
            for step in payload.get("steps", []):
                status = step.get("status", "pending")
                icon = "✓" if status == "completed" else " "
                print(f"  [{icon}] {step['id']}: {step['title']} ({step['capability']})")
        except Exception as e:
            print(f"Error loading plan: {e}")

    def show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found for the last mission.")
            return
        print(f"Artifacts for mission {self.last_result.mission_id}:")
        for artifact in self.last_result.artifacts:
            kind_icon = "📄" if artifact.kind == "report" else "📝" if artifact.kind == "log" else "📦"
            # Show relative path to workspace root
            try:
                rel_path = Path(artifact.path).relative_to(self.workspace_root)
            except ValueError:
                rel_path = artifact.path
            print(f"  {kind_icon} {artifact.title}: {rel_path}")

    def view_file(self, path_str: str):
        if not path_str:
            print("Usage: view <path>")
            return

        path = (self.workspace_root / path_str).resolve()
        if not path.is_relative_to(self.workspace_root):
            print(f"Access denied: {path_str} is outside workspace.")
            return

        if not path.exists():
            print(f"File not found: {path_str}")
            return

        if path.is_dir():
            print(f"{path_str} is a directory. Contents:")
            for item in path.iterdir():
                print(f"  {'📁' if item.is_dir() else '📄'} {item.name}")
            return

        try:
            content = path.read_text(encoding="utf-8")
            print(f"\n--- Content of {path_str} ---\n")
            print(content)
            print("\n--- End of Content ---")
        except Exception as e:
            print(f"Error reading file: {e}")

    async def resume_mission(self):
        if not self.last_mission_id:
            print("No mission to resume.")
            return
        try:
            payload = self.service.get_mission_payload(self.last_mission_id)
            print(f"Resuming mission: {payload.get('title')} ({self.last_mission_id})")
            self.last_result = await self.service.execute_payload(payload)
            self.save_session()
            self.show_status()
        except Exception as e:
            print(f"Error resuming mission: {e}")

    async def handle_mission(self, line: str):
        mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        if line.lower().startswith("refine "):
            if not self.last_result:
                print("Nothing to refine. Run a mission first.")
                return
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
            "mission_id": mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(f"Executing: {title}")
        self.last_result = await self.service.execute_payload(payload)
        self.last_mission_id = self.last_result.mission_id
        self.save_session()

        print(f"\nStatus: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")
            for artifact in self.last_result.artifacts:
                print(f"  - {artifact.title}")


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
    if payload:
        print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
