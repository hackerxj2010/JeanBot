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
    def __init__(self, workspace_root: str, workspace_id: str, mode: str):
        self.workspace_root = Path(workspace_root)
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(workspace_root=str(self.workspace_root), mode=self.mode)
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        self.history: list[str] = []
        self.last_result = None
        self.session_path = self.workspace_root / ".jeanbot" / "shell-session.json"
        self._load_session()

    def _load_session(self):
        if self.session_path.exists():
            try:
                data = json.loads(self.session_path.read_text(encoding="utf-8"))
                self.history = data.get("history", [])
                if "last_mission_id" in data:
                    self.mission_id = data["last_mission_id"]
            except Exception:
                pass

    def _save_session(self):
        try:
            self.session_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "history": self.history[-100:],  # Keep last 100 commands
                "last_mission_id": self.mission_id,
                "updated_at": uuid.uuid4().hex,  # Just for salt/change
            }
            self.session_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    async def run(self):
        try:
            import readline  # Enable history and line editing
            for cmd in self.history:
                readline.add_history(cmd)
        except ImportError:
            pass

        print(f"\033[96mJeanBot interactive shell ({self.mode} mode)\033[0m")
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
                self._save_session()

                if line.lower() == "help":
                    self._show_help()
                    continue

                if line.lower() == "history":
                    self._show_history()
                    continue

                if line.lower() == "artifacts":
                    self._show_artifacts()
                    continue

                if line.lower().startswith("view "):
                    self._view_artifact(line[5:].strip())
                    continue

                await self._handle_input(line)

            except (EOFError, KeyboardInterrupt):
                print("\nSession ended.")
                break
            except Exception as e:
                print(f"\n\033[91mError:\033[0m {e}")

    def _show_help(self):
        print("\033[1mCommands:\033[0m")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  artifacts         List current mission artifacts")
        print("  view <path>       View artifact content")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def _show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def _show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found for the current mission.")
            return

        print(f"\033[1mArtifacts for mission {self.mission_id}:\033[0m")
        for artifact in self.last_result.artifacts:
            icon = "📄"
            if artifact.kind == "report":
                icon = "📋"
            elif artifact.kind == "log":
                icon = "📝"
            print(f"  {icon} {artifact.title}: {artifact.path}")

    def _view_artifact(self, path_str: str):
        if not path_str:
            print("Usage: view <path>")
            return

        try:
            # Basic security check to stay within workspace
            target = Path(path_str).resolve()
            root = self.workspace_root.resolve()
            if not target.is_relative_to(root):
                print(f"\033[91mError:\033[0m Access denied for path outside workspace: {path_str}")
                return

            if not target.exists():
                print(f"\033[91mError:\033[0m File not found: {path_str}")
                return

            print(f"\n\033[1m--- {path_str} ---\033[0m")
            print(target.read_text(encoding="utf-8"))
            print("\033[1m---\033[0m\n")
        except Exception as e:
            print(f"\033[91mError:\033[0m {e}")

    async def _handle_input(self, line: str):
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
            "mission_id": self.mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(f"\033[93mExecuting:\033[0m {title}")
        self.last_result = await self.service.execute_payload(payload)

        color = "\033[92m" if self.last_result.status == "completed" else "\033[91m"
        print(f"\nStatus: {color}{self.last_result.status}\033[0m")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")
            for artifact in self.last_result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")


async def run_shell(args: argparse.Namespace):
    shell = InteractiveShell(args.workspace_root, args.workspace_id, args.mode)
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
