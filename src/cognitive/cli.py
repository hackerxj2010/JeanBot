from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from .executor import (
    MissionArtifact,
    MissionRunResult,
    StepExecutionDiagnostics,
    StepExecutionRecord,
)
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
        self.service = MissionExecutorService(workspace_root=workspace_root, mode=mode)
        self.last_result = None
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        self.history: list[str] = []
        self._load_session()

    def _session_path(self) -> Path:
        return self.workspace_root / ".jeanbot" / "shell-session.json"

    def _load_session(self):
        path = self._session_path()
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                self.history = data.get("history", [])
                self.mission_id = data.get("last_mission_id", self.mission_id)
            except Exception:
                pass

    def _save_session(self):
        path = self._session_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "history": self.history[-100:],  # Keep last 100 commands
            "last_mission_id": self.mission_id,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    async def run(self):
        try:
            import readline  # Enable history and line editing
            for cmd in self.history:
                readline.add_history(cmd)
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

                if line.lower() == "help":
                    self.show_help()
                    continue

                if line.lower() == "history":
                    for i, cmd in enumerate(self.history, 1):
                        print(f"  {i:3}  {cmd}")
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

                if line.lower().startswith("resume "):
                    self.resume_mission(line[7:].strip())
                    continue

                if line.lower().startswith("refine "):
                    await self.handle_refine(line[7:].strip())
                else:
                    await self.handle_mission(line)

            except EOFError:
                print("\nExiting JeanBot.")
                break
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    def show_help(self):
        print("\033[1mCommands:\033[0m")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show current mission status")
        print("  plan              Show mission plan")
        print("  artifacts         List mission artifacts")
        print("  view <path>       View file content")
        print("  resume <id>       Resume mission by ID")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def show_status(self):
        if not self.last_result:
            print("No active mission. Run a mission first.")
            return

        res = self.last_result
        print(f"\n\033[96m\033[1m--- Mission Status ---\033[0m")
        print(f"Mission ID: {res.mission_id}")
        status_color = "\033[92m" if res.status == "completed" else "\033[93m"
        print(f"Status:     {status_color}{res.status}\033[0m")
        print(f"Mode:       {res.execution_mode}")
        print(f"Summary:    {res.verification_summary}")
        if res.metrics:
            print(f"Score:      \033[1m{res.metrics.get('average_score', 0):.2f}\033[0m")
            print(f"Steps:      {res.metrics.get('completed_steps', 0)}/{res.metrics.get('total_steps', 0)}")
            print(f"Artifacts:  {res.metrics.get('total_artifacts', 0)}")

    def show_plan(self):
        if not self.last_result:
            print("No active mission. Run a mission first.")
            return

        print(f"\n\033[96m\033[1m--- Mission Plan ---\033[0m")
        for report in self.last_result.step_reports:
            is_ok = report.diagnostics and report.diagnostics.failure_class == "none"
            status_icon = "\033[92m✓\033[0m" if is_ok else "\033[91m✗\033[0m"
            score = report.diagnostics.overall_score if report.diagnostics else 0.0
            print(f" {status_icon} \033[1m{report.step_id:15}\033[0m (score: {score:.2f})")
            if report.summary:
                print(f"   {report.summary[:80]}...")

    def show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found.")
            return

        print(f"\n\033[96m\033[1m--- Mission Artifacts ---\033[0m")
        icons = {"report": "📄", "log": "📝", "data": "📦"}
        for art in self.last_result.artifacts:
            icon = icons.get(art.kind, "📎")
            print(f" {icon} \033[1m{art.title:25}\033[0m {art.path}")

    def show_file(self, path_str: str):
        try:
            target = (self.workspace_root / path_str).resolve()
            if not str(target).startswith(str(self.workspace_root.resolve())):
                print(f"Error: Access denied to {path_str}")
                return

            if not target.exists():
                print(f"Error: File {path_str} does not exist.")
                return

            print(f"\n\033[96m\033[1m--- Viewing: {path_str} ---\033[0m")
            print(target.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"Error reading file: {e}")

    def resume_mission(self, mission_id: str):
        mission_dir = self.workspace_root / ".jeanbot" / "missions" / mission_id
        run_path = mission_dir / "mission-run.json"
        if not run_path.exists():
            print(f"Error: Mission {mission_id} not found at {run_path}")
            return

        try:
            summary = json.loads(run_path.read_text(encoding="utf-8"))
            res_dict = summary.get("result", {})

            # Reconstruct MissionRunResult
            reports = [
                StepExecutionRecord(
                    step_id=r["step_id"],
                    started_at=r["started_at"],
                    attempts=r["attempts"],
                    summary=r["summary"],
                    diagnostics=StepExecutionDiagnostics(**r["diagnostics"]) if r.get("diagnostics") else None
                )
                for r in res_dict.get("step_reports", [])
            ]

            artifacts = [
                MissionArtifact(
                    id=a["id"],
                    kind=a["kind"],
                    title=a["title"],
                    path=a["path"],
                    created_at=a["created_at"],
                    metadata=a.get("metadata", {})
                )
                for a in res_dict.get("artifacts", [])
            ]

            self.last_result = MissionRunResult(
                mission_id=res_dict["mission_id"],
                status=res_dict["status"],
                execution_mode=res_dict["execution_mode"],
                verification_summary=res_dict["verification_summary"],
                outputs=res_dict.get("outputs", {}),
                memory_updates=res_dict.get("memory_updates", []),
                step_reports=reports,
                artifacts=artifacts,
                metrics=res_dict.get("metrics", {}),
                gaps=res_dict.get("gaps", []),
                decision_log=res_dict.get("decision_log", []),
                started_at=res_dict["started_at"],
                finished_at=res_dict["finished_at"]
            )
            self.mission_id = mission_id
            self._save_session()
            print(f"\033[92mSuccessfully resumed mission: {mission_id}\033[0m")
            self.show_status()
        except Exception as e:
            print(f"Error resuming mission: {e}")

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

    async def execute_mission(self, title: str, objective: str):
        payload = {
            "mission_id": self.mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(f"\033[93mExecuting: {title}\033[0m")
        self.last_result = await self.service.execute_payload(payload)

        status_color = "\033[92m" if self.last_result.status == "completed" else "\033[91m"
        print(f"\nStatus: {status_color}{self.last_result.status}\033[0m")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")
            for artifact in self.last_result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")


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
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
