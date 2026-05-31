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
            workspace_root=args.workspace_root,
            mode=args.mode,
            on_step_update=self.on_step_update,
        )
        self.mission_id: str | None = None
        self.history: list[str] = []

    def on_step_update(self, step_id: str, event: str):
        color = "\033[94m" if event == "started" else "\033[92m"
        reset = "\033[0m"
        print(f"  {color}[{event.upper()}]{reset} Step: {step_id}")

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
                print(f"\033[91m\nError: {e}\033[0m")

    async def handle_command(self, line: str):
        cmd = line.lower()
        if cmd == "help":
            self.show_help()
        elif cmd == "history":
            self.show_history()
        elif cmd == "status":
            await self.show_status()
        elif cmd == "plan":
            await self.show_plan()
        elif cmd == "artifacts":
            await self.show_artifacts()
        elif cmd.startswith("view "):
            await self.view_artifact(line[5:].strip())
        elif cmd.startswith("refine "):
            await self.refine_mission(line[7:].strip())
        else:
            await self.start_mission(line)

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show status of current or last mission")
        print("  plan              Show plan for current or last mission")
        print("  artifacts         List artifacts for current or last mission")
        print("  view <path>       View content of an artifact")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    async def show_status(self, mission_id: str | None = None):
        mid = mission_id or self.mission_id or self.service.get_last_mission_id()
        if not mid:
            print("No mission found.")
            return
        summary = self.service.get_mission_run_summary(mid)
        if not summary:
            print(f"No summary found for mission {mid}")
            return

        res = summary.get("result") or {}
        status = res.get("status", "unknown")
        color = "\033[92m" if status == "completed" else "\033[93m"
        reset = "\033[0m"

        print(f"Mission: {summary['mission']['title']} ({mid})")
        print(f"Status: {color}{status.upper()}{reset}")
        if res:
            print(f"Summary: {res.get('verification_summary', 'N/A')}")
            metrics = res.get("metrics", {})
            print(f"Progress: {metrics.get('completed_steps', 0)}/{metrics.get('total_steps', 0)} steps")
            print(f"Average Score: {metrics.get('average_score', 0.0)}")

    async def show_plan(self, mission_id: str | None = None):
        mid = mission_id or self.mission_id or self.service.get_last_mission_id()
        if not mid:
            print("No mission found.")
            return
        payload = self.service.get_mission_payload(mid)
        if not payload:
            print(f"No payload found for mission {mid}")
            return

        print(f"Plan for: {payload['title']}")
        for step in payload.get("steps", []):
            status = step.get("status", "pending")
            color = "\033[92m" if status == "completed" else "\033[94m" if status == "running" else ""
            reset = "\033[0m"
            print(f"  - [{color}{status.upper()}{reset}] {step['id']}: {step['title']}")
            print(f"    {step['description']}")

    async def show_artifacts(self, mission_id: str | None = None):
        mid = mission_id or self.mission_id or self.service.get_last_mission_id()
        if not mid:
            print("No mission found.")
            return
        summary = self.service.get_mission_run_summary(mid)
        if not summary or not summary.get("result"):
            print(f"No results found for mission {mid}")
            return

        artifacts = summary["result"].get("artifacts", [])
        print(f"Artifacts for mission {mid}:")
        for art in artifacts:
            print(f"  - {art['title']}: {art['path']}")

    async def view_artifact(self, path: str):
        p = Path(path)
        if not p.exists():
            # Try relative to workspace
            p = Path(self.args.workspace_root) / path

        if not p.exists():
            print(f"Artifact not found: {path}")
            return

        print(f"--- Content of {path} ---")
        print(p.read_text(encoding="utf-8"))
        print("--- End of Content ---")

    async def refine_mission(self, feedback: str):
        mid = self.mission_id or self.service.get_last_mission_id()
        if not mid:
            print("Nothing to refine. Run a mission first.")
            return

        summary = self.service.get_mission_run_summary(mid)
        res = summary.get("result") if summary else None

        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {res.get('verification_summary') if res else 'N/A'}"
        )
        title = f"Refinement: {feedback[:30]}..."
        await self.start_mission(objective, title)

    async def start_mission(self, objective: str, title: str | None = None):
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        payload = {
            "mission_id": self.mission_id,
            "workspace_id": self.args.workspace_id,
            "title": title or f"Mission: {objective[:30]}...",
            "objective": objective,
            "mode": self.args.mode,
        }

        print(f"Planning mission: {payload['title']}")
        bundle = await self.service.plan_mission(payload)

        print("\nProposed Plan:")
        for step in bundle.record.plan.steps:
            print(f"  - {step.id}: {step.title}")
            print(f"    {step.description}")

        confirm = input("\nExecute this plan? (Y/n): ").strip().lower()
        if confirm and confirm != "y":
            print("Mission cancelled.")
            return

        print(f"\nExecuting: {payload['title']}")
        result = await self.service.execute_bundle(bundle)

        print(f"\nStatus: {result.status}")
        print(f"Summary: {result.verification_summary}")
        if result.artifacts:
            print(f"Artifacts: {len(result.artifacts)}")
            for artifact in result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")


async def run_shell(args: argparse.Namespace):
    shell = InteractiveShell(args)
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
