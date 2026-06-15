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

    async def run(self):
        try:
            import readline  # Enable history and line editing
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
                await self.handle_command(line)

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    async def handle_command(self, line: str):
        if line.lower() == "help":
            self.show_help()
        elif line.lower() == "history":
            self.show_history()
        elif line.lower() == "status":
            self.show_status()
        elif line.lower().startswith("resume "):
            await self.resume_mission(line[7:].strip())
        elif line.lower().startswith("view "):
            self.view_artifact(line[5:].strip())
        elif line.lower().startswith("refine "):
            await self.refine_mission(line[7:].strip())
        else:
            await self.execute_mission(line)

    def show_help(self):
        print("Commands:")
        print("  help               Show this help")
        print("  history            Show command history")
        print("  status             Show status of current/last mission")
        print("  resume <id>        Resume a mission by ID")
        print("  view <path|id>     View artifact or workspace file content")
        print("  exit | quit        Exit shell")
        print("  <objective>        Plan and execute a mission")
        print("  refine <feedback>  Refine the last mission result with feedback")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def show_status(self):
        if not self.last_result:
            print("No active mission. Last mission ID:", self.mission_id)
            return

        res = self.last_result
        print(f"Current Mission ID: {res.mission_id}")
        print(f"Status: {res.status}")
        print(f"Steps: {len(res.step_reports)}")
        print(f"Artifacts: {len(res.artifacts)}")
        print(f"Verification: {res.verification_summary}")

    async def resume_mission(self, mission_id: str):
        print(f"Resuming mission: {mission_id}")
        try:
            payload = self.service.get_mission_payload(mission_id)
            self.mission_id = mission_id
            self.last_result = await self.service.execute_payload(payload)
            self.show_result(self.last_result)
        except Exception as e:
            print(f"Failed to resume mission {mission_id}: {e}")

    def view_artifact(self, target: str):
        path = Path(target)
        if not path.is_absolute():
            # Try finding in artifacts of last result
            if self.last_result:
                for art in self.last_result.artifacts:
                    if target == art.id or target == art.title or target == Path(art.path).name:
                        path = Path(art.path)
                        break

            if not path.exists():
                path = Path(self.args.workspace_root) / target

        if not path.exists():
            print(f"File not found: {target}")
            return

        print(f"--- Content of {path} ---")
        try:
            # Check for binary
            with open(path, "rb") as f:
                chunk = f.read(8000)
                if b"\0" in chunk:
                    print("[Binary file, cannot display content]")
                    return

            print(path.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"Error reading file: {e}")
        print("--- End of Content ---")

    async def execute_mission(self, objective: str):
        title = f"Mission: {objective[:30]}..."
        payload = {
            "mission_id": self.mission_id,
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
        title = f"Refinement: {feedback[:30]}..."
        payload = {
            "mission_id": self.mission_id,
            "workspace_id": self.args.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.args.mode,
        }

        print(f"Executing: {title}")
        self.last_result = await self.service.execute_payload(payload)
        self.show_result(self.last_result)

    def show_result(self, result):
        print(f"\nStatus: {result.status}")
        print(f"Summary: {result.verification_summary}")
        if result.artifacts:
            print(f"Artifacts: {len(result.artifacts)}")
            for artifact in result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")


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
