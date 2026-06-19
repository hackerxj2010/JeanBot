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
    def __init__(
        self,
        workspace_root: str,
        workspace_id: str = "workspace-interactive",
        mode: str = "local",
    ):
        self.workspace_root = Path(workspace_root).resolve()
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(workspace_root=str(self.workspace_root), mode=self.mode)
        self.last_result = None
        self.last_mission_id = None
        self.history: list[str] = []
        self.session_path = self.workspace_root / ".jeanbot" / "shell-session.json"

    async def initialize(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            pass
        self._load_session()

    def _load_session(self):
        if self.session_path.exists():
            try:
                data = json.loads(self.session_path.read_text(encoding="utf-8"))
                self.history = data.get("history", [])
                self.last_mission_id = data.get("last_mission_id")
                if self.last_mission_id:
                    try:
                        self.last_result = self.service.reconstruct_run_result(self.last_mission_id)
                    except Exception:
                        self.last_mission_id = None
            except Exception:
                pass

    def _save_session(self):
        try:
            self.session_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "history": self.history[-100:],  # Keep last 100
                "last_mission_id": self.last_mission_id,
            }
            self.session_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    async def run(self):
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
                self._save_session()

                if line.lower() == "help":
                    self._cmd_help()
                    continue

                if line.lower() == "history":
                    self._cmd_history()
                    continue

                if line.lower() == "status":
                    self._cmd_status()
                    continue

                if line.lower() == "plan":
                    self._cmd_plan()
                    continue

                if line.lower() == "artifacts":
                    self._cmd_artifacts()
                    continue

                if line.lower().startswith("view "):
                    self._cmd_view(line[5:].strip())
                    continue

                if line.lower() == "resume":
                    await self._cmd_resume()
                    continue

                if line.lower().startswith("refine "):
                    await self._cmd_refine(line[7:].strip())
                else:
                    await self._cmd_execute(line)

            except EOFError:
                print("\nGoodbye!")
                break
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    def _cmd_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show last mission status")
        print("  plan              Show last mission plan")
        print("  artifacts         List last mission artifacts")
        print("  view <path>       View artifact content")
        print("  resume            Resume the last mission")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def _cmd_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def _cmd_status(self):
        if not self.last_result:
            print("No active mission results.")
            return
        status_icon = "✅" if self.last_result.status == "completed" else "🔄"
        print(f"{status_icon} Status: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")

    def _cmd_plan(self):
        if not self.last_mission_id:
            print("No active mission.")
            return
        try:
            payload = self.service.get_mission_payload(self.last_mission_id)
            print(f"Plan for: {payload['title']}")
            for step in payload.get("steps", []):
                status_icon = "✅" if step["status"] == "completed" else "⏳"
                print(f"  {status_icon} {step['id']}: {step['title']}")
        except Exception as e:
            print(f"Error loading plan: {e}")

    def _cmd_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found.")
            return
        print(f"Artifacts ({len(self.last_result.artifacts)}):")
        for art in self.last_result.artifacts:
            icon = "📄" if art.kind == "report" else "📝" if art.kind == "log" else "📦"
            # Show relative path for cleaner output if possible
            try:
                display_path = Path(art.path).relative_to(self.workspace_root)
            except ValueError:
                display_path = art.path
            print(f"  {icon} {art.title}: {display_path}")

    def _cmd_view(self, path: str):
        if not path:
            print("Usage: view <path>")
            return
        # Security: ensure path is within workspace_root
        target_path = (self.workspace_root / path).resolve()
        if not self._is_within_workspace(target_path):
            print("Error: Access denied. Path is outside workspace.")
            return
        if not target_path.exists():
            print(f"Error: File not found: {path}")
            return
        if target_path.is_dir():
            print(f"Error: {path} is a directory.")
            return
        try:
            content = target_path.read_text(encoding="utf-8")
            print(f"\n--- {path} ---\n")
            print(content)
            print("\n--- END ---\n")
        except Exception as e:
            print(f"Error reading file: {e}")

    async def _cmd_resume(self):
        if not self.last_mission_id:
            print("Nothing to resume.")
            return
        print(f"Resuming mission: {self.last_mission_id}")
        try:
            payload = self.service.get_mission_payload(self.last_mission_id)
            self.last_result = await self.service.execute_payload(payload)
            self._display_result()
        except Exception as e:
            print(f"Error during resume: {e}")

    async def _cmd_refine(self, feedback: str):
        if not self.last_result:
            print("Nothing to refine. Run a mission first.")
            return
        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        title = f"Refinement: {feedback[:30]}..."
        await self._run_mission(title, objective)

    def _is_within_workspace(self, path: Path) -> bool:
        try:
            path.relative_to(self.workspace_root)
            return True
        except ValueError:
            return False

    async def _cmd_execute(self, objective: str):
        title = f"Mission: {objective[:30]}..."
        await self._run_mission(title, objective)

    async def _run_mission(self, title: str, objective: str):
        mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        payload = {
            "mission_id": mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }
        print(f"🔄 Executing: {title}")
        self.last_result = await self.service.execute_payload(payload)
        self.last_mission_id = self.last_result.mission_id
        self._save_session()
        self._display_result()

    def _display_result(self):
        if not self.last_result:
            return
        status_icon = "✅" if self.last_result.status == "completed" else "❌"
        print(f"\n{status_icon} Status: {self.last_result.status}")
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
        shell = InteractiveShell(
            workspace_root=args.workspace_root,
            workspace_id=args.workspace_id,
            mode=args.mode,
        )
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
