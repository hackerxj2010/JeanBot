from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence, Any

from .service import MissionExecutorService, MissionRunResult


class InteractiveShell:
    def __init__(
        self,
        workspace_root: str,
        workspace_id: str = "workspace-interactive",
        mode: str = "local",
    ):
        self.workspace_root = Path(workspace_root)
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(workspace_root=str(self.workspace_root), mode=self.mode)
        self.last_result: MissionRunResult | None = None
        self.last_mission_id: str | None = None
        self.history: list[str] = []
        self.session_path = self.workspace_root / ".jeanbot" / "shell-session.json"

    async def initialize(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            readline = None

        if self.session_path.exists():
            try:
                data = json.loads(self.session_path.read_text(encoding="utf-8"))
                self.history = data.get("history", [])
                if readline:
                    for cmd in self.history:
                        readline.add_history(cmd)
                self.last_mission_id = data.get("last_mission_id")
                if self.last_mission_id:
                    self.last_result = self.service.reconstruct_run_result(self.last_mission_id)
            except Exception:
                pass

    def _save_session(self):
        self.session_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "history": self.history[-100:],  # Keep last 100 commands
            "last_mission_id": self.last_mission_id,
            "last_result": self.service._result_to_dict(self.last_result) if self.last_result else None
        }
        self.session_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    async def run(self):
        print(f"JeanBot interactive shell ({self.mode} mode)")
        print(f"Workspace: {self.workspace_root} ({self.workspace_id})")
        if self.last_mission_id:
            print(f"Resumed session. Last mission: {self.last_mission_id}")
        print("Type 'exit' or 'quit' to end session. Type 'help' for commands.")

        while True:
            try:
                line = input("\njeanbot> ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    break

                self.history.append(line)
                self._save_session()

                if await self.dispatch_command(line):
                    continue

            except (EOFError, KeyboardInterrupt):
                print("\nExiting JeanBot shell.")
                break
            except Exception as e:
                print(f"\nError: {e}")

    async def dispatch_command(self, line: str) -> bool:
        cmd = line.lower()
        if cmd == "help":
            self.show_help()
            return True
        if cmd == "history":
            for i, cmd_text in enumerate(self.history, 1):
                print(f"  {i:3}  {cmd_text}")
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
            self.handle_view(line[5:].strip())
            return True
        if cmd.startswith("resume "):
            self.handle_resume(line[7:].strip())
            return True

        if cmd.startswith("refine "):
            await self.handle_refine(line[7:].strip())
            return True

        # Fallback to executing as a mission objective
        await self.handle_execute(line)
        return True

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show status of the last mission")
        print("  plan              Show the plan of the last mission")
        print("  artifacts         List artifacts from the last mission")
        print("  view <path>       View a file in the workspace")
        print("  resume <id>       Resume a specific mission")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    async def handle_execute(self, objective: str):
        mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        title = f"Mission: {objective[:30]}..."
        payload = {
            "mission_id": mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }
        print(f"Executing: {title} (ID: {mission_id})")
        self.last_result = await self.service.execute_payload(payload)
        self.last_mission_id = mission_id
        self._save_session()
        self.show_run_summary()

    async def handle_refine(self, feedback: str):
        if not self.last_result:
            print("Nothing to refine. Run a mission first.")
            return

        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        title = f"Refinement: {feedback[:30]}..."

        # Get last payload and merge
        payload = self.service.get_mission_payload(self.last_mission_id) or {}
        payload.update({
            "mission_id": mission_id,
            "title": title,
            "objective": objective,
        })

        print(f"Refining: {title} (ID: {mission_id})")
        self.last_result = await self.service.execute_payload(payload)
        self.last_mission_id = mission_id
        self._save_session()
        self.show_run_summary()

    def show_run_summary(self):
        if not self.last_result:
            return

        status_icon = "✅" if self.last_result.status == "completed" else "❌" if self.last_result.status == "failed" else "🔄"
        print(f"\n{status_icon} Status: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")
            for artifact in self.last_result.artifacts:
                icon = "📄" if artifact.kind == "report" else "📝" if artifact.kind == "log" else "📦"
                print(f"  {icon} {artifact.title}: {artifact.path}")

    def show_status(self):
        if not self.last_result:
            print("No active mission. Run a mission first.")
            return
        self.show_run_summary()

    def show_plan(self):
        if not self.last_result or not self.last_mission_id:
            print("No active mission. Run a mission first.")
            return

        payload = self.service.get_mission_payload(self.last_mission_id)
        if not payload or "steps" not in payload:
            print("Could not retrieve mission plan.")
            return

        print(f"\nPlan for {self.last_mission_id}:")
        for step in payload["steps"]:
            icon = "✅" if step["status"] == "completed" else "🔄" if step["status"] == "running" else "⏳"
            print(f"  {icon} {step['id']}: {step['title']} ({step['status']})")

    def show_artifacts(self):
        if not self.last_result:
            print("No active mission. Run a mission first.")
            return

        if not self.last_result.artifacts:
            print("No artifacts found for the last mission.")
            return

        print(f"\nArtifacts for {self.last_mission_id}:")
        for artifact in self.last_result.artifacts:
            icon = "📄" if artifact.kind == "report" else "📝" if artifact.kind == "log" else "📦"
            rel_path = artifact.path
            try:
                rel_path = str(Path(artifact.path).relative_to(self.workspace_root))
            except ValueError:
                pass
            print(f"  {icon} [{artifact.kind}] {artifact.title}")
            print(f"     Path: {rel_path}")

    def handle_view(self, path_str: str):
        if not path_str:
            print("Usage: view <path>")
            return

        target_path = (self.workspace_root / path_str).resolve()
        if not str(target_path).startswith(str(self.workspace_root.resolve())):
            print(f"Error: Access denied. Path is outside workspace: {path_str}")
            return

        if not target_path.exists():
            print(f"Error: File not found: {path_str}")
            return

        if target_path.is_dir():
            print(f"Error: Path is a directory: {path_str}")
            return

        try:
            # Check for binary file by reading the first 1024 bytes
            with open(target_path, "rb") as f:
                chunk = f.read(1024)
                if b"\x00" in chunk:
                    print(f"Error: File appears to be binary: {path_str}")
                    return

            content = target_path.read_text(encoding="utf-8")
            print(f"\n--- Content of {path_str} ---")
            print(content)
            print("--- End of content ---")
        except Exception as e:
            print(f"Error reading file: {e}")

    def handle_resume(self, mission_id: str):
        if not mission_id:
            print("Usage: resume <mission_id>")
            return

        result = self.service.reconstruct_run_result(mission_id)
        if not result:
            print(f"Error: Could not reconstruct mission {mission_id}. Ensure it exists in .jeanbot/missions.")
            return

        self.last_result = result
        self.last_mission_id = mission_id
        self._save_session()
        print(f"Successfully resumed mission: {mission_id}")
        self.show_run_summary()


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
