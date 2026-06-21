from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence

from .service import MissionExecutorService


class InteractiveShell:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.service = MissionExecutorService(workspace_root=args.workspace_root, mode=args.mode)
        self.workspace_root = Path(args.workspace_root)
        self.session_path = self.workspace_root / ".jeanbot" / "shell-session.json"
        self.last_result = None
        self.last_mission_id = None
        self.history: list[str] = []

    async def initialize(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            pass

        if self.session_path.exists():
            try:
                data = json.loads(self.session_path.read_text(encoding="utf-8"))
                self.history = data.get("history", [])
                self.last_mission_id = data.get("last_mission_id")
                if self.last_mission_id:
                    try:
                        self.last_result = self.service.reconstruct_run_result(self.last_mission_id)
                    except Exception:
                        pass
            except Exception:
                pass

    def save_session(self):
        self.session_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "history": self.history,
            "last_mission_id": self.last_mission_id,
        }
        self.session_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    async def run(self):
        await self.initialize()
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

                if await self.handle_command(line):
                    continue

                await self.execute_mission(line)

            except EOFError:
                print("\nExiting...")
                break
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    async def handle_command(self, line: str) -> bool:
        cmd = line.lower().split()
        base = cmd[0]

        if base == "help":
            self.show_help()
            return True
        if base == "history":
            self.show_history()
            return True
        if base == "status":
            self.show_status()
            return True
        if base == "plan":
            await self.show_plan(line)
            return True
        if base == "artifacts":
            self.show_artifacts()
            return True
        if base == "view":
            self.view_artifact(cmd[1:] if len(cmd) > 1 else [])
            return True
        if base == "resume":
            await self.resume_mission(cmd[1:] if len(cmd) > 1 else [])
            return True
        if base == "refine":
            await self.refine_mission(line[6:].strip())
            return True

        return False

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show status of the last mission")
        print("  plan <objective>  Show execution plan for an objective")
        print("  artifacts         List artifacts from the last mission")
        print("  view <path>       View artifact content")
        print("  resume [id]       Resume a mission by ID or the last mission")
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

        status_icon = "✅" if self.last_result.status == "completed" else "❌" if self.last_result.status == "failed" else "🔄"
        print(f"Last Mission: {self.last_result.mission_id}")
        print(f"Status: {status_icon} {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        print(f"Steps: {len(self.last_result.step_reports)}")
        print(f"Artifacts: {len(self.last_result.artifacts)}")

    async def show_plan(self, line: str):
        objective = line[4:].strip()
        if not objective:
            print("Usage: plan <objective>")
            return

        payload = {
            "workspace_id": self.args.workspace_id,
            "title": f"Plan: {objective[:30]}...",
            "objective": objective,
            "mode": self.args.mode,
        }
        plan = await self.service.plan_payload(payload)
        print(f"\nProposed Plan for: {objective}")
        for step in plan.get("steps", []):
            print(f"  [{step['id']}] {step['title']}")
            print(f"    {step['description']}")

    def show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found.")
            return

        print(f"Artifacts for mission {self.last_result.mission_id}:")
        for artifact in self.last_result.artifacts:
            icon = "📄" if artifact.kind == "report" else "📝" if artifact.kind == "log" else "📦"
            rel_path = Path(artifact.path).relative_to(self.workspace_root) if Path(artifact.path).is_absolute() else artifact.path
            print(f"  {icon} {artifact.title} ({rel_path})")

    def view_artifact(self, args: list[str]):
        if not args:
            print("Usage: view <path>")
            return

        path_str = args[0]
        try:
            target_path = (self.workspace_root / path_str).resolve()
            if not str(target_path).startswith(str(self.workspace_root.resolve())):
                print(f"Error: Access denied. {path_str} is outside the workspace.")
                return

            if not target_path.exists():
                print(f"Error: File not found: {path_str}")
                return

            if target_path.is_dir():
                print(f"Error: {path_str} is a directory.")
                return

            # Basic binary check
            with open(target_path, "rb") as f:
                chunk = f.read(1024)
                if b"\0" in chunk:
                    print(f"Error: {path_str} appears to be a binary file.")
                    return

            print(f"\n--- {path_str} ---")
            print(target_path.read_text(encoding="utf-8"))
            print("--- END ---\n")
        except Exception as e:
            print(f"Error reading file: {e}")

    async def resume_mission(self, args: list[str]):
        mission_id = args[0] if args else self.last_mission_id
        if not mission_id:
            print("No mission ID provided and no previous mission to resume.")
            return

        print(f"Resuming mission: {mission_id}")
        try:
            payload = self.service.get_mission_payload(mission_id)
            self.last_mission_id = mission_id
            self.last_result = await self.service.finalize_distributed_payload(payload)
            self.show_status()
            self.save_session()
        except Exception as e:
            print(f"Error resuming mission: {e}")

    async def refine_mission(self, feedback: str):
        if not self.last_result:
            print("Nothing to refine. Run a mission first.")
            return
        if not feedback:
            print("Usage: refine <feedback>")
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

        mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        payload = {
            "mission_id": mission_id,
            "workspace_id": self.args.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.args.mode,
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


async def run_command(args: argparse.Namespace) -> dict:
    if args.command == "write-template":
        service = MissionExecutorService(workspace_root=".")
        path = service.write_payload_template(args.output)
        return {"command": "write-template", "output": str(Path(path))}

    if args.command == "shell":
        shell = InteractiveShell(args)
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
