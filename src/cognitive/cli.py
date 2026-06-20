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
        self.service = MissionExecutorService(
            workspace_root=args.workspace_root, mode=args.mode
        )
        self.last_result = None
        self.last_mission_id = None
        self.history: list[str] = []
        self.session_path = Path(args.workspace_root) / ".jeanbot" / "shell-session.json"

    async def initialize(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            pass

        if self.session_path.exists():
            try:
                session = json.loads(self.session_path.read_text(encoding="utf-8"))
                self.history = session.get("history", [])
                self.last_mission_id = session.get("last_mission_id")
                if self.last_mission_id:
                    try:
                        self.last_result = self.service.reconstruct_run_result(
                            self.last_mission_id
                        )
                    except Exception:
                        pass
            except Exception:
                pass

    def save_session(self):
        self.session_path.parent.mkdir(parents=True, exist_ok=True)
        last_run_at = None
        try:
            from .executor import utc_now_iso
            last_run_at = utc_now_iso()
        except ImportError:
            pass

        session = {
            "history": self.history,
            "last_mission_id": self.last_mission_id,
            "last_run_at": last_run_at,
        }

        self.session_path.write_text(
            json.dumps(session, indent=2, sort_keys=True), encoding="utf-8"
        )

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

                if line.lower() == "help":
                    self.show_help()
                    continue

                if line.lower() == "history":
                    self.show_history()
                    continue

                if line.lower() == "status":
                    self.show_status()
                    continue

                if line.lower() == "plan":
                    self.show_plan()
                    continue

                if line.lower() == "artifacts":
                    self.show_artifacts()
                    continue

                if line.lower().startswith("view "):
                    self.show_file(line[5:].strip())
                    continue

                if line.lower() == "resume":
                    await self.cmd_resume()
                    continue

                await self.handle_command(line)

            except (EOFError, KeyboardInterrupt):
                self.save_session()
                print("\nSession ended and saved.")
                break
            except Exception as e:
                print(f"\nError: {e}")

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show status of the last mission")
        print("  plan              Show the plan of the last mission")
        print("  artifacts         List artifacts of the last mission")
        print("  view <path>       View content of a file or artifact")
        print("  resume            Resume the last mission")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def show_status(self):
        if not self.last_result:
            print("No active mission status available.")
            return

        res = self.last_result
        status_icon = "✅" if res.status == "completed" else "🔄" if res.status == "running" else "❌"
        print(f"\nMission: {res.mission_id}")
        print(f"Status: {status_icon} {res.status}")
        print(f"Mode: {res.execution_mode}")
        print(f"Summary: {res.verification_summary}")
        print(f"Steps: {len(res.step_reports)} reports")
        print(f"Artifacts: {len(res.artifacts)} files")

    def show_plan(self):
        if not self.last_mission_id:
            print("No plan available.")
            return

        try:
            payload = self.service.get_mission_payload(self.last_mission_id)
            print(f"\nPlan for {self.last_mission_id} (v{payload.get('plan_version', 1)}):")
            for step in payload.get("steps", []):
                status_icon = "✅" if step.get("status") == "completed" else "🔄" if step.get("status") == "running" else "⏳"
                print(f"  {status_icon} {step['id']}: {step['title']}")
                print(f"      {step['description']}")
        except Exception as e:
            print(f"Error loading plan: {e}")

    def show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts available.")
            return

        print(f"\nArtifacts for {self.last_result.mission_id}:")
        for artifact in self.last_result.artifacts:
            icon = "📄" if artifact.kind == "report" else "📝" if artifact.kind == "log" else "📦"
            print(f"  {icon} {artifact.title}: {artifact.path}")

    def show_file(self, path_str: str):
        try:
            # Check if it's a relative path from workspace root
            path = (Path(self.args.workspace_root) / path_str).resolve()
            if not path.exists():
                # Check if it's an absolute path that's within workspace root
                path = Path(path_str).resolve()
                if not path.exists():
                    print(f"File not found: {path_str}")
                    return

            # Basic security check
            root = Path(self.args.workspace_root).resolve()
            try:
                path.relative_to(root)
            except ValueError:
                print("Access denied: path is outside workspace root.")
                return

            if path.is_dir():
                print(f"Directory: {path}")
                for item in sorted(path.iterdir()):
                    print(f"  {'📁' if item.is_dir() else '📄'} {item.name}")
                return

            print(f"\n--- Content of {path.name} ---")
            # Simple check for binary files
            content = path.read_bytes()
            if b"\x00" in content[:1024]:
                print(f"Binary file ({len(content)} bytes)")
            else:
                print(content.decode("utf-8", errors="replace"))
            print("--- End of content ---\n")
        except Exception as e:
            print(f"Error viewing file: {e}")

    async def cmd_resume(self):
        if not self.last_mission_id:
            print("No mission to resume.")
            return

        try:
            payload = self.service.get_mission_payload(self.last_mission_id)
            print(f"Resuming mission: {self.last_mission_id}")
            self.last_result = await self.service.execute_payload(payload)
            self.save_session()
            self.show_result(self.last_result)
        except Exception as e:
            print(f"Error resuming mission: {e}")

    async def handle_command(self, line: str):
        if line.lower().startswith("refine "):
            await self.cmd_refine(line[7:].strip())
        else:
            await self.cmd_execute(line)

    async def cmd_execute(self, objective: str):
        mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        title = f"Mission: {objective[:30]}..."
        payload = {
            "mission_id": mission_id,
            "workspace_id": self.args.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.args.mode,
        }
        print(f"Executing: {title}")
        self.last_result = await self.service.execute_payload(payload)
        self.last_mission_id = mission_id
        self.save_session()
        self.show_result(self.last_result)

    async def cmd_refine(self, feedback: str):
        if not self.last_result:
            print("Nothing to refine. Run a mission first.")
            return

        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        title = f"Refinement: {feedback[:30]}..."
        payload = {
            "mission_id": mission_id,
            "workspace_id": self.args.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.args.mode,
        }
        print(f"Executing refinement: {title}")
        self.last_result = await self.service.execute_payload(payload)
        self.last_mission_id = mission_id
        self.save_session()
        self.show_result(self.last_result)

    def show_result(self, result):
        status_icon = "✅" if result.status == "completed" else "❌"
        print(f"\nStatus: {status_icon} {result.status}")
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
