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
        self.session_id = str(uuid.uuid4())
        self.history: list[str] = []
        self.last_mission_id: str | None = None
        self.session_file = Path(args.workspace_root) / ".jeanbot" / "shell-session.json"

    def _load_session(self):
        if self.session_file.exists():
            try:
                data = json.loads(self.session_file.read_text(encoding="utf-8"))
                self.history = data.get("history", [])
                self.last_mission_id = data.get("last_mission_id")
                try:
                    import readline
                    for line in self.history:
                        readline.add_history(line)
                except ImportError:
                    pass
            except Exception:
                pass

    def _save_session(self):
        self.session_file.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "history": self.history[-100:],
            "last_mission_id": self.last_mission_id,
            "session_id": self.session_id,
        }
        self.session_file.write_text(json.dumps(data, indent=2), encoding="utf-8")

    async def run(self):
        try:
            import readline
        except ImportError:
            pass

        self._load_session()
        print(f"\n\033[96mJeanBot Interactive Shell\033[0m ({self.args.mode} mode)")
        print(f"Workspace: {self.args.workspace_root} ({self.args.workspace_id})")
        print("Type 'help' for available commands, 'exit' to quit.")

        while True:
            try:
                line = input("\n\033[1mjeanbot>\033[0m ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    break

                self.history.append(line)
                self._save_session()

                if line.lower() == "help":
                    self.show_help()
                elif line.lower() == "history":
                    self.show_history()
                elif line.lower() == "missions":
                    self.show_missions()
                elif line.lower().startswith("inspect "):
                    self.inspect_mission(line[8:].strip())
                elif line.lower() == "artifacts":
                    self.show_artifacts()
                elif line.lower().startswith("artifacts "):
                    self.show_artifacts(line[10:].strip())
                elif line.lower().startswith("view "):
                    self.view_artifact(line[5:].strip())
                elif line.lower().startswith("refine "):
                    await self.handle_refine(line)
                else:
                    await self.handle_mission(line)

            except (EOFError, KeyboardInterrupt):
                print("\nSession ended.")
                break
            except Exception as e:
                print(f"\n\033[91mError:\033[0m {e}")

    def show_help(self):
        print("\n\033[94mCommands:\033[0m")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  missions          List previous missions")
        print("  inspect <id>      Show details of a specific mission")
        print("  artifacts [id]    List artifacts from current or specific mission")
        print("  view <path>       Display the content of an artifact")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def show_history(self):
        print("\n\033[94mCommand History:\033[0m")
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def show_missions(self):
        missions = self.service.list_missions()
        print("\n\033[94mRecent Missions:\033[0m")
        if not missions:
            print("  No missions found.")
            return
        for m_id in missions[:10]:
            marker = "*" if m_id == self.last_mission_id else " "
            print(f" {marker} {m_id}")

    def inspect_mission(self, mission_id: str):
        if not mission_id:
            print("Usage: inspect <mission_id>")
            return
        try:
            data = self.service.load_mission_result(mission_id)
            mission = data.get("mission", {})
            result = data.get("result", {})
            print(f"\n\033[94mMission: {mission_id}\033[0m")
            print(f"  Title: {mission.get('title')}")
            print(f"  Objective: {mission.get('objective')}")
            print(f"  Status: {result.get('status')}")
            print(f"  Summary: {result.get('verification_summary')}")
        except Exception as e:
            print(f"Error loading mission: {e}")

    def show_artifacts(self, mission_id: str | None = None):
        target_id = mission_id or self.last_mission_id
        if not target_id:
            print("No mission selected. Run a mission or specify an ID.")
            return
        try:
            data = self.service.load_mission_result(target_id)
            artifacts = data.get("result", {}).get("artifacts", [])
            print(f"\n\033[94mArtifacts for {target_id}:\033[0m")
            if not artifacts:
                print("  No artifacts found.")
                return
            for a in artifacts:
                icon = "📄" if a.get("kind") == "report" else "📝" if a.get("kind") == "log" else "📦"
                print(f"  {icon} {a.get('title')} -> {a.get('path')}")
        except Exception as e:
            print(f"Error loading artifacts: {e}")

    def view_artifact(self, path: str):
        if not path:
            print("Usage: view <artifact_path>")
            return
        try:
            target = Path(path).resolve()
            root = Path(self.args.workspace_root).resolve()
            if not target.is_relative_to(root):
                print(f"Security error: {path} is outside workspace root.")
                return
            if not target.exists():
                print(f"File not found: {path}")
                return
            print(f"\n\033[94mViewing: {path}\033[0m")
            print("-" * 40)
            print(target.read_text(encoding="utf-8"))
            print("-" * 40)
        except Exception as e:
            print(f"Error reading file: {e}")

    async def handle_mission(self, objective: str):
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
        result = await self.service.execute_payload(payload)
        self.last_mission_id = result.mission_id
        self._save_session()
        self.print_result(result)

    async def handle_refine(self, line: str):
        if not self.last_mission_id:
            print("Nothing to refine. Run a mission first.")
            return

        try:
            last_result_data = self.service.load_mission_result(self.last_mission_id)
            verification_summary = last_result_data.get("result", {}).get("verification_summary", "N/A")
        except Exception:
            verification_summary = "N/A"

        feedback = line[7:].strip()
        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {verification_summary}"
        )
        title = f"Refinement: {feedback[:30]}..."

        payload = {
            "mission_id": f"refine-{uuid.uuid4().hex[:8]}",
            "workspace_id": self.args.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.args.mode,
        }

        print(f"Executing: {title}")
        result = await self.service.execute_payload(payload)
        self.last_mission_id = result.mission_id
        self._save_session()
        self.print_result(result)

    def print_result(self, result):
        status_color = "\033[92m" if result.status == "completed" else "\033[93m"
        print(f"\nStatus: {status_color}{result.status}\033[0m")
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
