from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import uuid
from pathlib import Path
from typing import Sequence

from .service import MissionExecutorService, MissionRecord, MissionRunResult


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
        self.last_result: MissionRunResult | None = None
        self.active_mission: MissionRecord | None = None
        self.history: list[str] = []
        self.session_path = self.workspace_root / ".jeanbot" / "shell-session.json"

    async def initialize(self):
        await self._load_session()

    async def _load_session(self):
        if self.session_path.exists():
            try:
                data = json.loads(self.session_path.read_text(encoding="utf-8"))
                self.history = data.get("history", [])
                self.workspace_id = data.get("workspace_id", self.workspace_id)
                mission_id = data.get("last_mission_id")
                if mission_id:
                    try:
                        payload = self.service.get_mission_payload(mission_id)
                        self.active_mission = await self.service.plan_payload(payload)
                        # If the mission has active_execution, we can restore last_result
                        if "active_execution" in payload:
                            ae = payload["active_execution"]
                            # Reconstruct a basic MissionRunResult from active_execution
                            from .executor import MissionRunResult
                            self.last_result = MissionRunResult(
                                mission_id=mission_id,
                                status=ae.get("status", "completed"),
                                execution_mode=ae.get("execution_mode", "local"),
                                verification_summary=ae.get("verification_summary", ""),
                                outputs=ae.get("outputs", {}),
                                memory_updates=ae.get("memory_updates", []),
                                step_reports=payload.get("step_reports", []), # this might be tricky
                                artifacts=payload.get("artifacts", []), # also tricky
                                metrics=ae.get("metrics", {}),
                                gaps=ae.get("gaps", []),
                                decision_log=payload.get("decision_log", []),
                                started_at=ae.get("started_at", ""),
                                finished_at=ae.get("finished_at", ""),
                            )
                    except Exception:
                        pass
            except Exception:
                pass

    def _save_session(self):
        self.session_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "history": self.history,
            "workspace_id": self.workspace_id,
            "last_mission_id": self.active_mission.objective.id if self.active_mission else None,
        }
        self.session_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    async def execute_mission(self, objective: str, title: str | None = None):
        title = title or f"Mission: {objective[:30]}..."
        payload = {
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }
        print(f"🔄 Executing: {title}")
        self.last_result = await self.service.execute_payload(payload)
        # Re-plan to get the latest state, using the generated mission ID
        payload["mission_id"] = self.last_result.mission_id
        self.active_mission = await self.service.plan_payload(payload)
        self._save_session()
        self._print_result(self.last_result)

    def _print_result(self, result: MissionRunResult):
        print(f"\nStatus: {self._status_icon(result.status)} {result.status}")
        print(f"Summary: {result.verification_summary}")
        if result.artifacts:
            print(f"Artifacts: {len(result.artifacts)}")
            for artifact in result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")

    def _status_icon(self, status: str) -> str:
        if status == "completed":
            return "✅"
        if status == "running":
            return "🔄"
        if status == "failed":
            return "❌"
        return "⚪"

    async def run(self):
        try:
            import readline
        except ImportError:
            pass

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

                parts = line.split(maxsplit=1)
                cmd = parts[0].lower()
                args = parts[1] if len(parts) > 1 else ""

                if cmd == "help":
                    self.cmd_help()
                elif cmd == "history":
                    self.cmd_history()
                elif cmd == "status":
                    self.cmd_status()
                elif cmd == "plan":
                    self.cmd_plan()
                elif cmd == "artifacts":
                    self.cmd_artifacts()
                elif cmd == "view":
                    self.cmd_view(args)
                elif cmd == "resume":
                    await self.cmd_resume(args)
                elif cmd == "refine":
                    await self.cmd_refine(args)
                else:
                    await self.execute_mission(line)

            except EOFError:
                print("\nExiting...")
                break
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    def cmd_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show status of the active mission")
        print("  plan              Show the plan for the active mission")
        print("  artifacts         List artifacts from the active mission")
        print("  view <path>       View content of an artifact or workspace file")
        print("  resume [id]       Resume a mission by ID or the last active mission")
        print("  refine <feedback> Refine the last mission result with feedback")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a new mission")

    def cmd_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def cmd_status(self):
        if not self.active_mission:
            print("No active mission.")
            return
        print(f"Active Mission: {self.active_mission.objective.title}")
        print(f"ID: {self.active_mission.objective.id}")
        if self.last_result:
            print(f"Status: {self._status_icon(self.last_result.status)} {self.last_result.status}")
            print(f"Summary: {self.last_result.verification_summary}")
        else:
            print("Status: ⚪ pending execution")

    def cmd_plan(self):
        if not self.active_mission or not self.active_mission.plan:
            print("No active plan.")
            return
        print(f"Plan (v{self.active_mission.plan.version}):")
        for step in self.active_mission.plan.steps:
            print(f"  {self._status_icon(step.status)} {step.id}: {step.title}")
            print(f"      {step.description}")

    def cmd_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found.")
            return
        print(f"Artifacts ({len(self.last_result.artifacts)}):")
        for artifact in self.last_result.artifacts:
            print(f"  - {artifact.title}: {artifact.path} ({artifact.kind})")

    def cmd_view(self, path_str: str):
        if not path_str:
            print("Usage: view <path>")
            return

        # Resolve path and ensure it's within workspace_root
        try:
            path = Path(path_str)
            if not path.is_absolute():
                path = (self.workspace_root / path).resolve()
            else:
                path = path.resolve()

            if not str(path).startswith(str(self.workspace_root)):
                print(f"Access denied: {path_str} is outside of workspace root.")
                return
        except Exception as e:
            print(f"Invalid path: {e}")
            return

        if not path.exists():
            print(f"File not found: {path}")
            return

        try:
            # Basic binary check
            with open(path, "rb") as f:
                chunk = f.read(8000)
                if b"\0" in chunk:
                    print(f"Binary file: {path_str} (cannot display)")
                    return

            print(f"--- {path_str} ---")
            print(path.read_text(encoding="utf-8"))
            print(f"--- End of {path_str} ---")
        except Exception as e:
            print(f"Error reading file: {e}")

    async def cmd_resume(self, mission_id: str):
        mission_id = mission_id or (self.active_mission.objective.id if self.active_mission else None)
        if not mission_id:
            print("No mission to resume.")
            return

        try:
            payload = self.service.get_mission_payload(mission_id)
            print(f"🔄 Resuming mission: {payload['title']} ({mission_id})")
            self.last_result = await self.service.execute_payload(payload)
            self.active_mission = await self.service.plan_payload(payload)
            self._save_session()
            self._print_result(self.last_result)
        except Exception as e:
            print(f"Error resuming mission: {e}")

    async def cmd_refine(self, feedback: str):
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
    if args.command != "shell":
        print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        pass
