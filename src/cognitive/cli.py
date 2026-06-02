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
    # ANSI Colors
    GREEN = "\033[92m"
    BLUE = "\033[94m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    RESET = "\033[0m"
    BOLD = "\033[1m"

    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.service = MissionExecutorService(
            workspace_root=args.workspace_root,
            mode=args.mode,
            on_step_update=self.on_step_update,
        )
        self.history: list[str] = []
        self.last_result = None
        self.last_mission_id = None

    def on_step_update(self, mission_id: str, step_id: str, status: str):
        color = self.BLUE
        if status == "completed":
            color = self.GREEN
        elif status == "failed":
            color = self.RED

        print(f"  {color}➜{self.RESET} Step {self.BOLD}{step_id}{self.RESET}: {status.upper()}")

    async def run(self):
        try:
            import readline
        except ImportError:
            pass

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
                await self.handle_command(line)

            except EOFError:
                print("\nExiting")
                break
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    async def handle_command(self, line: str):
        cmd_parts = line.split()
        cmd = cmd_parts[0].lower()

        if cmd == "help":
            self.cmd_help()
        elif cmd == "history":
            self.cmd_history()
        elif cmd == "status":
            await self.cmd_status()
        elif cmd == "plan":
            self.cmd_plan()
        elif cmd == "artifacts":
            self.cmd_artifacts()
        elif cmd == "view":
            self.cmd_view(cmd_parts[1:])
        elif cmd == "refine":
            await self.cmd_refine(" ".join(cmd_parts[1:]))
        else:
            await self.cmd_objective(line)

    def cmd_help(self):
        print(f"{self.BOLD}Interactive Commands:{self.RESET}")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show status of the current or last mission")
        print("  plan              Show the plan of the current or last mission")
        print("  artifacts         List artifacts created by the last mission")
        print("  view <path>       View the content of an artifact or file")
        print("  refine <feedback> Refine the last mission result with feedback")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")

    def cmd_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    async def cmd_status(self):
        mission_id = self.last_mission_id or self.service.get_last_mission_id()
        if not mission_id:
            print("No missions found.")
            return

        summary = self.service.get_mission_run_summary(mission_id)
        if not summary:
            print(f"No summary found for mission {mission_id}")
            return

        result = summary.get("result", {})
        status = result.get("status", "unknown")
        status_color = self.GREEN if status == "completed" else self.RED

        print(f"Mission: {self.BOLD}{summary['mission']['title']}{self.RESET} ({mission_id})")
        print(f"Status: {status_color}{status.upper()}{self.RESET}")
        print(f"Verification: {result.get('verification_summary', 'N/A')}")

        metrics = result.get("metrics", {})
        if metrics:
            print(
                f"Progress: {metrics.get('completed_steps', 0)}/{metrics.get('total_steps', 0)} steps"
            )

    def cmd_plan(self):
        mission_id = self.last_mission_id or self.service.get_last_mission_id()
        if not mission_id:
            print("No missions found.")
            return

        payload = self.service.get_mission_payload(mission_id)
        if not payload:
            print(f"No payload found for mission {mission_id}")
            return

        print(f"Plan for: {self.BOLD}{payload['title']}{self.RESET}")
        for step in payload.get("steps", []):
            status = step.get("status", "pending")
            color = self.GREEN if status == "completed" else self.YELLOW
            print(f"  - [{step['capability']}] {step['title']} ({color}{status}{self.RESET})")

    def cmd_artifacts(self):
        if not self.last_result:
            mission_id = self.last_mission_id or self.service.get_last_mission_id()
            if not mission_id:
                print("No missions found.")
                return
            summary = self.service.get_mission_run_summary(mission_id)
            if not summary or "result" not in summary:
                print(f"No results found for mission {mission_id}")
                return
            artifacts = summary["result"].get("artifacts", [])
        else:
            artifacts = self.last_result.artifacts

        if not artifacts:
            print("No artifacts found.")
            return

        print(f"{self.BOLD}Mission Artifacts:{self.RESET}")
        for art in artifacts:
            # Handle both dataclass and dict formats
            title = getattr(art, "title", art.get("title") if isinstance(art, dict) else "Unknown")
            path = getattr(art, "path", art.get("path") if isinstance(art, dict) else "Unknown")
            print(f"  - {title}: {path}")

    def cmd_view(self, paths: list[str]):
        if not paths:
            print("Usage: view <path>")
            return

        target = " ".join(paths)
        path = Path(self.args.workspace_root) / target
        if not path.exists():
            # Try as absolute path or relative to missions
            path = Path(target)

        if not path.exists():
            print(f"File not found: {target}")
            return

        try:
            print(f"\n{self.BOLD}Viewing: {target}{self.RESET}")
            print("-" * 40)
            print(path.read_text(encoding="utf-8"))
            print("-" * 40)
        except Exception as e:
            print(f"Error reading file: {e}")

    async def cmd_objective(self, objective: str):
        title = f"Mission: {objective[:30]}..."
        payload = {
            "workspace_id": self.args.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.args.mode,
        }
        await self.execute_mission(payload)

    async def cmd_refine(self, feedback: str):
        if not self.last_result:
            print("Nothing to refine. Run a mission first.")
            return

        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        title = f"Refinement: {feedback[:30]}..."
        payload = {
            "mission_id": self.last_mission_id,
            "workspace_id": self.args.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.args.mode,
        }
        await self.execute_mission(payload)

    async def execute_mission(self, payload: dict):
        print(f"Planning: {self.BOLD}{payload['title']}{self.RESET}")
        bundle = self.service.plan_mission(payload)
        self.last_mission_id = bundle.record.objective.id

        if bundle.record.plan:
            print("\nProposed Plan:")
            for step in bundle.record.plan.steps:
                print(f"  - [{step.capability}] {step.title}")

        confirm = input(f"\nProceed with execution? {self.BOLD}(Y/n){self.RESET}: ").strip().lower()
        if confirm and confirm != "y":
            print("Aborted.")
            return

        print(f"\n{self.BLUE}Executing: {payload['title']}{self.RESET}")
        self.last_result = await self.service.execute_bundle(bundle)

        status_color = self.GREEN if self.last_result.status == "completed" else self.RED
        print(f"\nStatus: {status_color}{self.BOLD}{self.last_result.status.upper()}{self.RESET}")
        print(f"Summary: {self.last_result.verification_summary}")

        if self.last_result.artifacts:
            print(f"\nArtifacts: {len(self.last_result.artifacts)}")
            for artifact in self.last_result.artifacts:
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
