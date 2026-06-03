from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence

from .service import MissionExecutorService, MissionExecutionBundle


class InteractiveShell:
    # ANSI color codes
    HEADER = "\033[95m"
    OKBLUE = "\033[94m"
    OKCYAN = "\033[96m"
    OKGREEN = "\033[92m"
    WARNING = "\033[93m"
    FAIL = "\033[91m"
    ENDC = "\033[0m"
    BOLD = "\033[1m"
    UNDERLINE = "\033[4m"

    def __init__(self, workspace_root: str, workspace_id: str, mode: str):
        self.workspace_root = workspace_root
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(
            workspace_root=workspace_root,
            mode=mode,
            on_step_update=self._on_step_update
        )
        self.last_bundle: MissionExecutionBundle | None = None
        self.last_result = None
        self.history: list[str] = []

    def _on_step_update(self, mission_id: str, step_id: str, status: str):
        color = self.ENDC
        if status == "started":
            color = self.OKBLUE
        elif status == "completed":
            color = self.OKGREEN
        elif status == "failed":
            color = self.FAIL

        print(f"\n[{color}{status.upper()}{self.ENDC}] Step: {self.BOLD}{step_id}{self.ENDC}")

    async def run(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            pass

        print(f"{self.BOLD}{self.HEADER}JeanBot Interactive Shell{self.ENDC} ({self.OKCYAN}{self.mode}{self.ENDC} mode)")
        print(f"Workspace: {self.UNDERLINE}{self.workspace_root}{self.ENDC} ({self.workspace_id})")
        print("Type 'exit' or 'quit' to end session. Type 'help' for commands.")

        while True:
            try:
                line = input(f"\n{self.OKGREEN}jeanbot>{self.ENDC} ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    break

                self.history.append(line)

                parts = line.split()
                cmd = parts[0].lower()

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
                elif cmd == "view":
                    self.view_artifact(parts[1:])
                elif cmd == "refine":
                    await self.handle_refine(line[7:].strip())
                else:
                    await self.handle_mission(line)

            except KeyboardInterrupt:
                print(f"\n{self.WARNING}Interrupt received, type 'exit' to quit.{self.ENDC}")
            except EOFError:
                print(f"\n{self.BOLD}Exiting{self.ENDC}")
                break
            except Exception as e:
                print(f"\n{self.FAIL}Error: {e}{self.ENDC}")

    def show_help(self):
        print(f"{self.BOLD}Commands:{self.ENDC}")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show last mission status and metrics")
        print("  plan              Show last mission plan steps")
        print("  artifacts         List artifacts from last mission")
        print("  view <path>       Read an artifact file")
        print("  refine <feedback> Refine the last mission result with feedback")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a new mission")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def show_status(self):
        if not self.last_result:
            print(f"{self.WARNING}No mission has been run yet.{self.ENDC}")
            return

        res = self.last_result
        print(f"{self.BOLD}Mission Status: {self.OKGREEN if res.status == 'completed' else self.FAIL}{res.status.upper()}{self.ENDC}")
        print(f"Summary: {res.verification_summary}")

        metrics = res.metrics
        print(f"{self.BOLD}Metrics:{self.ENDC}")
        print(f"  Steps: {metrics.get('completed_steps')}/{metrics.get('total_steps')}")
        print(f"  Score: {metrics.get('average_score')}")
        print(f"  Artifacts: {metrics.get('total_artifacts')}")

    def show_plan(self):
        bundle = self.last_bundle
        if not bundle or not bundle.record.plan:
            print(f"{self.WARNING}No mission plan available.{self.ENDC}")
            return

        print(f"{self.BOLD}Mission Plan (v{bundle.record.plan.version}):{self.ENDC}")
        for step in bundle.record.plan.steps:
            status_color = self.OKGREEN if step.status == "completed" else self.OKBLUE if step.status == "running" else ""
            print(f"  - [{status_color}{step.status}{self.ENDC}] {self.BOLD}{step.id}{self.ENDC}: {step.title}")
            print(f"    {step.description}")

    def show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print(f"{self.WARNING}No artifacts found.{self.ENDC}")
            return

        print(f"{self.BOLD}Artifacts:{self.ENDC}")
        for artifact in self.last_result.artifacts:
            # Simple path relativization
            try:
                rel_path = Path(artifact.path).relative_to(Path(self.workspace_root).absolute())
            except ValueError:
                rel_path = artifact.path
            print(f"  - {self.BOLD}{artifact.title}{self.ENDC} ({artifact.kind})")
            print(f"    Path: {self.OKCYAN}{rel_path}{self.ENDC}")

    def view_artifact(self, path_parts: list[str]):
        if not path_parts:
            print(f"{self.FAIL}Usage: view <path>{self.ENDC}")
            return

        path_str = " ".join(path_parts)
        path = Path(path_str)
        if not path.is_absolute():
            path = Path(self.workspace_root) / path

        if not path.exists():
            print(f"{self.FAIL}File not found: {path}{self.ENDC}")
            return

        if not path.is_file():
            print(f"{self.FAIL}Path is not a file: {path}{self.ENDC}")
            return

        print(f"\n{self.BOLD}--- Content of {path.name} ---{self.ENDC}")
        print(path.read_text(encoding="utf-8"))
        print(f"{self.BOLD}--- End of Content ---{self.ENDC}")

    async def handle_mission(self, objective: str):
        title = f"Mission: {objective[:30]}..."
        payload = {
            "mission_id": f"shell-{uuid.uuid4().hex[:8]}",
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(f"{self.OKBLUE}Planning mission...{self.ENDC}")
        bundle = self.service.plan_mission(payload)
        self.last_bundle = bundle

        print(f"\n{self.BOLD}Proposed Plan:{self.ENDC}")
        for i, step in enumerate(bundle.record.plan.steps, 1):
            print(f"  {i}. {self.BOLD}{step.title}{self.ENDC} ({step.capability})")
            print(f"     {step.description}")

        confirm = input(f"\n{self.WARNING}Execute this plan? (Y/n): {self.ENDC}").strip().lower()
        if confirm not in ("", "y", "yes"):
            print(f"{self.WARNING}Mission cancelled.{self.ENDC}")
            return

        print(f"\n{self.BOLD}{self.OKGREEN}Starting mission execution...{self.ENDC}")
        self.last_result = await self.service.execute_bundle(bundle)

        print(f"\n{self.BOLD}{self.OKGREEN}Mission COMPLETED{self.ENDC}")
        print(f"Summary: {self.last_result.verification_summary}")

    async def handle_refine(self, feedback: str):
        if not self.last_result:
            print(f"{self.FAIL}Nothing to refine. Run a mission first.{self.ENDC}")
            return

        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        await self.handle_mission(objective)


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
        shell = InteractiveShell(args.workspace_root, args.workspace_id, args.mode)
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
    if payload:
        print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
