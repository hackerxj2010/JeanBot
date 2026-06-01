from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence

from .service import MissionExecutorService, MissionExecutionBundle


class InteractiveShell:
    def __init__(self, workspace_root: str, workspace_id: str, mode: str = "local"):
        self.workspace_root = workspace_root
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(
            workspace_root=workspace_root,
            mode=mode,
            on_step_update=self.on_step_update
        )
        self.history: list[str] = []
        self.last_bundle: MissionExecutionBundle | None = None
        self.last_result = None

    async def on_step_update(self, mission_id: str, step_id: str, status: str):
        color = "\033[0m"
        if status == "started":
            color = "\033[94m"  # Blue
        elif status == "completed":
            color = "\033[92m"  # Green
        elif status == "failed":
            color = "\033[91m"  # Red

        print(f"  {color}[{status.upper()}]\033[0m Step: {step_id}")

    def print_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  plan              Show the current mission plan")
        print("  status            Show progress of the active mission")
        print("  artifacts         List generated artifacts")
        print("  view <path>       View artifact content")
        print("  refine <feedback> Refine the last mission result with feedback")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")

    async def run(self):
        try:
            import readline
        except ImportError:
            pass

        print(f"JeanBot interactive shell ({self.mode} mode)")
        print(f"Workspace: {self.workspace_root} ({self.workspace_id})")
        print("Type 'help' for commands.")

        while True:
            try:
                line = input("\njeanbot> ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    break

                self.history.append(line)

                parts = line.split()
                cmd = parts[0].lower()

                if cmd == "help":
                    self.print_help()
                elif cmd == "history":
                    for i, c in enumerate(self.history, 1):
                        print(f"  {i:3}  {c}")
                elif cmd == "plan":
                    await self.handle_plan()
                elif cmd == "status":
                    await self.handle_status()
                elif cmd == "artifacts":
                    await self.handle_artifacts()
                elif cmd == "view":
                    if len(parts) < 2:
                        print("Usage: view <path>")
                    else:
                        # Join all parts after 'view' to support paths with spaces
                        self.handle_view(" ".join(parts[1:]))
                elif cmd == "refine":
                    if len(parts) < 2:
                        print("Usage: refine <feedback>")
                    else:
                        await self.handle_refine(" ".join(parts[1:]))
                else:
                    await self.handle_objective(line)

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except EOFError:
                print("\nExiting")
                break
            except Exception as e:
                print(f"\nError: {e}")

    async def handle_objective(self, objective: str):
        payload = {
            "workspace_id": self.workspace_id,
            "title": f"Mission: {objective[:30]}...",
            "objective": objective,
            "mode": self.mode,
        }

        print(f"Planning: {payload['title']}")
        self.last_bundle = self.service.plan_mission(payload)

        print("\nProposed Plan:")
        for step in self.last_bundle.record.plan.steps:
            print(f"  - [{step.capability}] {step.title}: {step.description}")

        confirm = input("\nExecute this plan? (Y/n): ").strip().lower()
        if confirm not in ("", "y", "yes"):
            print("Execution cancelled.")
            return

        print(f"\nExecuting mission: {self.last_bundle.record.objective.id}")
        self.last_result = await self.service.execute_bundle(self.last_bundle)

        print(f"\nStatus: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")

    async def handle_refine(self, feedback: str):
        if not self.last_result:
            print("Nothing to refine. Run a mission first.")
            return

        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        await self.handle_objective(objective)

    async def handle_plan(self):
        if not self.last_bundle:
            last_id = self.service.get_last_mission_id()
            if last_id:
                summary = self.service.get_mission_run_summary(last_id)
                if summary and "mission" in summary:
                    # Prefer steps from mission-run summary which are more descriptive
                    payload = self.service.get_mission_payload(last_id)
                    steps = payload.get("steps", []) if payload else []

                    print(f"Plan for mission: {last_id}")
                    for step in steps:
                        print(f"  - [{step.get('capability')}] {step.get('title')}")
                    return
            print("No active or previous mission plan found.")
            return

        print(f"Current plan for mission: {self.last_bundle.record.objective.id}")
        for step in self.last_bundle.record.plan.steps:
            print(f"  - [{step.capability}] {step.title} ({step.status})")

    async def handle_status(self):
        mission_id = None
        if self.last_bundle:
            mission_id = self.last_bundle.record.objective.id
        else:
            mission_id = self.service.get_last_mission_id()

        if not mission_id:
            print("No mission status available.")
            return

        summary = self.service.get_mission_run_summary(mission_id)
        if not summary:
            print(f"No run summary found for mission: {mission_id}")
            return

        res = summary.get("result", {})
        metrics = res.get("metrics", {})
        print(f"Mission: {mission_id}")
        print(f"Status: {res.get('status')}")
        print(f"Steps: {metrics.get('completed_steps')}/{metrics.get('total_steps')}")
        print(f"Average Score: {metrics.get('average_score')}")

    async def handle_artifacts(self):
        mission_id = None
        if self.last_bundle:
            mission_id = self.last_bundle.record.objective.id
        else:
            mission_id = self.service.get_last_mission_id()

        if not mission_id:
            print("No artifacts found.")
            return

        summary = self.service.get_mission_run_summary(mission_id)
        if not summary:
            print(f"Mission {mission_id} has no artifacts yet.")
            return

        paths = summary.get("artifact_paths", [])
        if not paths:
            print("No artifacts generated.")
            return

        print(f"Artifacts for mission: {mission_id}")
        for path in paths:
            print(f"  - {Path(path).relative_to(self.workspace_root)}")

    def handle_view(self, artifact_path: str):
        # Try relative to workspace root first
        full_path = Path(self.workspace_root) / artifact_path
        if not full_path.exists():
            # Try absolute or direct
            full_path = Path(artifact_path)

        if not full_path.exists():
            print(f"File not found: {artifact_path}")
            return

        try:
            print(f"--- Content: {artifact_path} ---")
            print(full_path.read_text(encoding="utf-8"))
            print("--- End ---")
        except Exception as e:
            print(f"Error reading file: {e}")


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
            mode=args.mode
        )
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
