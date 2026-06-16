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
        self.service = MissionExecutorService(workspace_root=workspace_root, mode=mode)
        self.last_result = None
        self.history: list[str] = []

    async def run(self):
        try:
            import readline  # Enable history and line editing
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
                await self.handle_command(line)

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except EOFError:
                print("\nEOF received, exiting.")
                break
            except Exception as e:
                print(f"\nError: {e}")

    async def handle_command(self, line: str):
        cmd_lower = line.lower()

        if cmd_lower == "help":
            self.show_help()
        elif cmd_lower == "history":
            self.show_history()
        elif cmd_lower == "status":
            self.show_status()
        elif cmd_lower == "plan":
            self.show_plan()
        elif cmd_lower == "artifacts":
            self.show_artifacts()
        elif cmd_lower.startswith("view "):
            self.view_artifact(line[5:].strip())
        elif cmd_lower.startswith("resume "):
            await self.resume_mission(line[7:].strip())
        elif cmd_lower.startswith("refine "):
            await self.refine_mission(line[7:].strip())
        else:
            await self.execute_mission(line)

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show current mission status")
        print("  plan              Show current mission plan")
        print("  artifacts         List mission artifacts")
        print("  view <path>       View artifact content")
        print("  resume <id>       Resume a previous mission")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a new mission")
        print("  refine <feedback> Refine the last mission result")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def show_status(self):
        if not self.last_result:
            print("No active mission.")
            return

        result = self.last_result
        status_icon = "✅" if result.status == "completed" else "❌" if result.status == "failed" else "🔄"

        print(f"Mission: {result.mission_id} {status_icon}")
        print(f"Status: {result.status}")
        print(f"Steps: {len(result.step_reports)}")

        completed = len([r for r in result.step_reports if r.diagnostics and r.diagnostics.failure_class == "none"])
        print(f"Progress: {completed}/{len(result.step_reports)} steps passed")

        if result.verification_summary:
            print(f"Summary: {result.verification_summary}")

        if result.gaps:
            print("Gaps:")
            for gap in result.gaps:
                print(f"  - {gap}")

    def show_plan(self):
        if not self.last_result:
            print("No active mission.")
            return

        mission_id = self.last_result.mission_id
        try:
            payload = self.service.get_mission_payload(mission_id)
            print(f"Plan for: {payload.get('title', 'Unknown')}")
            print(f"Objective: {payload.get('objective', 'N/A')}")
            print("\nSteps:")
            for step in payload.get("steps", []):
                status = step.get("status", "pending")
                icon = "✅" if status == "completed" else "🔄" if status == "running" else "⏳"
                print(f"  {icon} {step.get('id', '???')}: {step.get('title', 'No Title')}")
                print(f"     {step.get('description', '')}")
        except Exception as e:
            print(f"Failed to load plan: {e}")

    def show_artifacts(self):
        if not self.last_result:
            print("No active mission.")
            return

        if not self.last_result.artifacts:
            print("No artifacts found.")
            return

        print(f"Artifacts ({len(self.last_result.artifacts)}):")
        for artifact in self.last_result.artifacts:
            kind_icon = "📄" if artifact.kind == "report" else "📝" if artifact.kind == "log" else "📦"
            print(f"  {kind_icon} {artifact.title}")
            print(f"     Path: {artifact.path}")
            print(f"     Kind: {artifact.kind}")

    def view_artifact(self, path: str):
        # Prevent traversal outside workspace if using relative path
        if ".." in path:
            print(f"Access denied: {path}")
            return

        target = Path(path)
        if not target.exists() and self.last_result:
            # Try relative to workspace
            target = Path(self.workspace_root) / path

        if not target.exists():
            print(f"Artifact not found: {path}")
            return

        if target.is_dir():
            print(f"Path is a directory: {path}")
            return

        print(f"--- {target.name} ---")
        try:
            # Simple binary check
            with open(target, "rb") as f:
                chunk = f.read(8000)
                if b"\0" in chunk:
                    print(f"Binary file ({target.stat().st_size} bytes)")
                    return

            print(target.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"Error reading file: {e}")
        print("-" * (len(target.name) + 8))

    async def resume_mission(self, mission_id: str):
        print(f"Resuming mission: {mission_id}")
        try:
            payload = self.service.get_mission_payload(mission_id)
            print(f"Executing resumption: {payload['title']}")
            self.last_result = await self.service.execute_payload(payload)
            self.print_result(self.last_result)
        except Exception as e:
            print(f"Failed to resume mission: {e}")

    async def refine_mission(self, feedback: str):
        if not self.last_result:
            print("Nothing to refine. Run a mission first.")
            return
        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        title = f"Refinement: {feedback[:30]}..."
        await self.execute_mission(objective, title)

    async def execute_mission(self, objective: str, title: str | None = None):
        if not title:
            title = f"Mission: {objective[:30]}..."

        # Generate fresh ID for every new mission objective
        mission_id = f"shell-{uuid.uuid4().hex[:8]}"

        payload = {
            "mission_id": mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(f"Executing: {title} (ID: {mission_id})")
        self.last_result = await self.service.execute_payload(payload)
        self.print_result(self.last_result)

    def print_result(self, result):
        status_icon = "✅" if result.status == "completed" else "❌" if result.status == "failed" else "🔄"
        print(f"\nStatus: {result.status} {status_icon}")
        print(f"Summary: {result.verification_summary}")
        if result.artifacts:
            print(f"Artifacts: {len(result.artifacts)}")
            for artifact in result.artifacts:
                kind_icon = "📄" if artifact.kind == "report" else "📝" if artifact.kind == "log" else "📦"
                print(f"  {kind_icon} {artifact.title}: {artifact.path}")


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
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
