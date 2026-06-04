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
        self.workspace_root = workspace_root
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(
            workspace_root=workspace_root,
            mode=mode,
            on_step_update=self.on_step_update,
        )
        self.last_result = None
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        self.history: list[str] = []

    def on_step_update(self, step_id: str, status: str):
        colors = {
            "started": "\033[94m",  # OKBLUE
            "completed": "\033[92m",  # OKGREEN
            "failed": "\033[91m",  # FAIL
        }
        end_color = "\033[0m"
        color = colors.get(status, "")
        print(f"  {color}[{status.upper()}] {step_id}{end_color}")

    async def run(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            pass

        print(f"JeanBot interactive shell ({self.mode} mode)")
        print(f"Workspace: {self.workspace_root} ({self.workspace_id})")
        print(f"Current Mission: {self.mission_id}")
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
                    self.view_artifact(line[5:].strip())
                    continue

                if line.lower().startswith("resume "):
                    self.mission_id = line[7:].strip()
                    print(f"Resuming mission: {self.mission_id}")
                    await self.handle_resume()
                    continue

                if line.lower().startswith("refine "):
                    await self.handle_refine(line[7:].strip())
                else:
                    await self.handle_mission(line)

            except EOFError:
                print("\nExiting")
                break
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show current mission status")
        print("  plan              Show the mission plan")
        print("  artifacts         List mission artifacts")
        print("  view <path>       View artifact content")
        print("  resume <id>       Resume mission by ID")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def show_status(self):
        if not self.last_result:
            print("No active mission.")
            return
        print(f"Mission ID: {self.mission_id}")
        print(f"Status: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")

    def show_plan(self):
        if not self.last_result or not hasattr(self.last_result, "step_reports"):
            print("No plan available. Run a mission first.")
            return
        print(f"Plan (version {self.last_result.metrics.get('plan_version', 1)}):")
        for report in self.last_result.step_reports:
            status = "✓" if report.diagnostics and report.diagnostics.failure_class == "none" else "✗"
            print(f"  {status} {report.step_id}: {report.summary}")

    def show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found.")
            return
        print(f"Artifacts ({len(self.last_result.artifacts)}):")
        for artifact in self.last_result.artifacts:
            print(f"  - {artifact.title}: {artifact.path}")

    def view_artifact(self, path: str):
        try:
            content = Path(path).read_text(encoding="utf-8")
            print(f"\n--- {path} ---\n")
            print(content)
            print("\n--- END ---\n")
        except Exception as e:
            print(f"Error reading artifact: {e}")

    async def handle_resume(self):
        payload = {
            "mission_id": self.mission_id,
            "workspace_id": self.workspace_id,
            "title": "Resumption Probe",
            "objective": "Resume and report status.",
            "mode": self.mode,
            "steps": [],
        }
        try:
            self.last_result = await self.service.execute_payload(payload)
            self.show_status()
        except Exception as e:
            print(f"Mission {self.mission_id} not found or could not be resumed: {e}")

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

        print(f"Executing: {title}")
        self.last_result = await self.service.execute_payload(payload)

        print(f"\nStatus: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")
            for artifact in self.last_result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")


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
