from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from datetime import datetime, timezone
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
        self.service = MissionExecutorService(workspace_root=str(workspace_root), mode=mode)
        self.last_result = None
        self.last_mission_id = None
        self.history: list[str] = []
        self.session_path = self.workspace_root / ".jeanbot" / "shell-session.json"

    def _setup_readline(self):
        try:
            import readline
            readline.clear_history()
            for cmd in self.history:
                readline.add_history(cmd)
        except ImportError:
            pass

    def load_session(self):
        if not self.session_path.exists():
            return
        try:
            data = json.loads(self.session_path.read_text(encoding="utf-8"))
            self.last_mission_id = data.get("last_mission_id")
            self.history = data.get("command_history", [])
            # Try to reconstruct last result if possible
            if self.last_mission_id:
                try:
                    mission_run_path = (
                        self.workspace_root
                        / ".jeanbot"
                        / "missions"
                        / self.last_mission_id
                        / "mission-run.json"
                    )
                    if mission_run_path.exists():
                        run_data = json.loads(mission_run_path.read_text(encoding="utf-8"))
                        result_dict = run_data.get("result", {})
                        from .executor import MissionRunResult, StepExecutionRecord, MissionArtifact

                        self.last_result = MissionRunResult(
                            mission_id=result_dict.get("mission_id"),
                            status=result_dict.get("status"),
                            execution_mode=result_dict.get("execution_mode"),
                            verification_summary=result_dict.get("verification_summary"),
                            outputs=result_dict.get("outputs", {}),
                            memory_updates=result_dict.get("memory_updates", []),
                            step_reports=[
                                StepExecutionRecord(**report)
                                if isinstance(report, dict) else report
                                for report in result_dict.get("step_reports", [])
                            ],
                            artifacts=[
                                MissionArtifact(**art)
                                if isinstance(art, dict) else art
                                for art in result_dict.get("artifacts", [])
                            ],
                            metrics=result_dict.get("metrics", {}),
                            gaps=result_dict.get("gaps", []),
                            decision_log=result_dict.get("decision_log", []),
                            started_at=result_dict.get("started_at"),
                            finished_at=result_dict.get("finished_at"),
                        )
                except Exception as e:
                    print(f"Warning: Failed to reconstruct last result: {e}")
        except Exception as e:
            print(f"Warning: Failed to load session: {e}")

    def save_session(self):
        self.session_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "last_mission_id": self.last_mission_id,
            "command_history": self.history,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self.session_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    async def run(self):
        self.load_session()
        self._setup_readline()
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

                await self.handle_command(line)
            except EOFError:
                print("\nExiting...")
                break
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    async def handle_command(self, line: str):
        self.history.append(line)
        self.save_session()
        cmd = line.lower()

        if cmd == "help":
            self.show_help()
        elif cmd == "history":
            self.show_history()
        elif cmd == "status":
            self.show_status()
        elif cmd == "plan":
            self.show_plan()
        elif cmd == "artifacts":
            self.show_artifacts()
        elif cmd.startswith("view "):
            self.view_artifact(line[5:].strip())
        elif cmd == "resume":
            await self.handle_resume()
        elif cmd.startswith("refine "):
            await self.handle_refine(line[7:].strip())
        else:
            await self.handle_mission(line)

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show current mission status")
        print("  plan              Show current mission plan")
        print("  artifacts         List mission artifacts")
        print("  view <path>       View artifact content")
        print("  resume            Resume last mission")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    async def handle_refine(self, feedback: str):
        if not self.last_result:
            print("Nothing to refine. Run a mission first.")
            return

        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        title = f"Refinement: {feedback[:30]}..."
        await self.execute_mission(title, objective)

    async def handle_mission(self, objective: str):
        title = f"Mission: {objective[:30]}..."
        await self.execute_mission(title, objective)

    async def execute_mission(self, title: str, objective: str, mission_id: str | None = None):
        if not mission_id:
            mission_id = f"shell-{uuid.uuid4().hex[:8]}"

        payload = {
            "mission_id": mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(f"Executing: {title}")
        self.last_result = await self.service.execute_payload(payload)
        self.last_mission_id = mission_id
        self.save_session()

        print(f"\nStatus: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")
            for artifact in self.last_result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")

    def show_status(self):
        if not self.last_result:
            print("No active mission.")
            return
        print(f"Mission: {self.last_mission_id}")
        print(f"Status: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        print(f"Metrics: {self.last_result.metrics}")

    def show_plan(self):
        if not self.last_mission_id:
            print("No active mission.")
            return
        payload_path = self.workspace_root / ".jeanbot" / "missions" / self.last_mission_id / "mission-payload.json"
        if not payload_path.exists():
            print("Mission payload not found.")
            return
        payload = json.loads(payload_path.read_text(encoding="utf-8"))
        print(f"Plan for: {payload.get('title')}")
        for step in payload.get("steps", []):
            status_icon = "✓" if step.get("status") == "completed" else " "
            print(f" [{status_icon}] {step.get('id')}: {step.get('title')}")

    def show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found.")
            return
        print("Artifacts:")
        for artifact in self.last_result.artifacts:
            icon = "📄" if artifact.kind == "report" else "📝" if artifact.kind == "log" else "📦"
            print(f"  {icon} {artifact.title}: {artifact.path}")

    def view_artifact(self, path: str):
        artifact_path = Path(path)
        if not artifact_path.is_absolute():
            artifact_path = self.workspace_root / artifact_path

        try:
            # Prevent directory traversal
            artifact_path = artifact_path.resolve()
            if not str(artifact_path).startswith(str(self.workspace_root.resolve())):
                print("Error: Access denied. Path is outside workspace root.")
                return

            if not artifact_path.exists():
                print(f"Error: File not found: {path}")
                return
            print(f"\n--- Content of {path} ---\n")
            print(artifact_path.read_text(encoding="utf-8"))
            print("\n--- End of Content ---\n")
        except Exception as e:
            print(f"Error viewing artifact: {e}")

    async def handle_resume(self):
        if not self.last_mission_id:
            print("No mission to resume.")
            return

        payload_path = self.workspace_root / ".jeanbot" / "missions" / self.last_mission_id / "mission-payload.json"
        if not payload_path.exists():
            print("Mission payload not found. Cannot resume.")
            return

        payload = json.loads(payload_path.read_text(encoding="utf-8"))
        print(f"Resuming mission: {self.last_mission_id}")
        await self.execute_mission(
            payload.get("title", "Resumed Mission"),
            payload.get("objective", ""),
            mission_id=self.last_mission_id
        )


async def run_shell(args: argparse.Namespace):
    shell = InteractiveShell(
        workspace_root=args.workspace_root,
        workspace_id=args.workspace_id,
        mode=args.mode,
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
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
