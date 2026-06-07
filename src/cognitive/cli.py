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
        self.workspace_root = Path(workspace_root)
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(workspace_root=str(workspace_root), mode=mode)
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        self.history: list[str] = []
        self.last_result = None
        self.last_bundle = None

    def print_blue(self, text: str):
        print(f"\033[94m{text}\033[0m")

    def print_green(self, text: str):
        print(f"\033[92m{text}\033[0m")

    def print_red(self, text: str):
        print(f"\033[91m{text}\033[0m")

    def print_yellow(self, text: str):
        print(f"\033[93m{text}\033[0m")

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
                    self.handle_view(parts[1:])
                elif cmd == "resume":
                    await self.handle_resume(parts[1:])
                elif cmd == "refine":
                    await self.handle_refine(line[7:].strip())
                else:
                    await self.handle_mission(line)

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                self.print_red(f"\nError: {e}")

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show current mission status")
        print("  plan              Show current mission plan")
        print("  artifacts         Show mission artifacts")
        print("  view <path>       View a file in the workspace")
        print("  resume <id>       Resume a previous mission")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def show_status(self):
        if not self.last_result:
            print("No mission has been executed yet.")
            return

        print(f"Mission ID: {self.last_result.mission_id}")
        print(f"Status: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.metrics:
            m = self.last_result.metrics
            print(f"Metrics: {m.get('completed_steps', 0)}/{m.get('total_steps', 0)} steps, {m.get('total_artifacts', 0)} artifacts")

    def show_plan(self):
        if not self.last_bundle or not self.last_bundle.record.plan:
            print("No plan available.")
            return

        print(f"Plan Version: {self.last_bundle.record.plan.version}")
        for step in self.last_bundle.record.plan.steps:
            status_color = self.get_status_color(step.status)
            print(f"  - [{status_color}{step.status.upper()}\033[0m] {step.id}: {step.title}")

    def show_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts available.")
            return

        print(f"Artifacts ({len(self.last_result.artifacts)}):")
        for artifact in self.last_result.artifacts:
            print(f"  - {artifact.title} ({artifact.kind})")
            print(f"    Path: {artifact.path}")

    async def handle_resume(self, args: list[str]):
        if not args:
            self.print_red("Usage: resume <id>")
            return

        target_id = args[0]
        # Attempt to load the mission payload from .jeanbot/missions/{id}/mission-payload.json
        payload_path = self.workspace_root / ".jeanbot" / "missions" / target_id / "mission-payload.json"
        if not payload_path.exists():
            self.print_red(f"Mission payload not found: {target_id}")
            return

        try:
            payload = json.loads(payload_path.read_text(encoding="utf-8"))
            # When resuming, we want to use the same mission_id
            self.mission_id = target_id
            self.print_blue(f"Resuming mission: {payload.get('title', target_id)}")
            await self.handle_mission(payload["objective"], title=payload.get("title"))
        except Exception as e:
            self.print_red(f"Error resuming mission: {e}")

    def handle_view(self, args: list[str]):
        if not args:
            self.print_red("Usage: view <path>")
            return

        path_str = " ".join(args)
        # Sandbox check
        try:
            target_path = (self.workspace_root / path_str).resolve()
            if not str(target_path).startswith(str(self.workspace_root.resolve())):
                self.print_red(f"Access denied: {path_str} is outside workspace")
                return

            if not target_path.exists():
                self.print_red(f"File not found: {path_str}")
                return

            if not target_path.is_file():
                self.print_red(f"Not a file: {path_str}")
                return

            # Size check (1MB)
            if target_path.stat().st_size > 1024 * 1024:
                self.print_red(f"File too large (>1MB): {path_str}")
                return

            # Read and binary check
            content_bytes = target_path.read_bytes()
            if b"\x00" in content_bytes:
                self.print_red(f"Binary file detected: {path_str}")
                return

            self.print_blue(f"--- {path_str} ---")
            print(content_bytes.decode("utf-8", errors="replace"))
            self.print_blue("-" * (len(path_str) + 8))

        except Exception as e:
            self.print_red(f"Error viewing file: {e}")

    def get_status_color(self, status: str) -> str:
        if status == "completed":
            return "\033[92m"  # Green
        if status == "running":
            return "\033[94m"  # Blue
        if status == "ready":
            return "\033[93m"  # Yellow
        if status == "failed":
            return "\033[91m"  # Red
        return ""

    async def handle_refine(self, feedback: str):
        if not self.last_result:
            self.print_red("Nothing to refine. Run a mission first.")
            return
        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        await self.handle_mission(objective, title=f"Refinement: {feedback[:30]}...")

    def on_step_update(self, step):
        status_color = self.get_status_color(step.status)
        self.print_blue(f"  [{status_color}{step.status.upper()}\033[0m] {step.id}: {step.title}")

    async def handle_mission(self, objective: str, title: str | None = None):
        if not title:
            title = f"Mission: {objective[:30]}..."

        payload = {
            "mission_id": self.mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        self.print_blue(f"Executing: {title}")

        # We need to capture the bundle to show the plan later
        self.last_bundle = self.service.build_bundle(payload)
        self.last_result = await self.last_bundle.executor.execute(
            self.last_bundle.record,
            self.last_bundle.context,
            on_step_update=self.on_step_update
        )
        # Ensure we persist the summary just like execute_payload does
        self.service._persist_run_summary(self.last_bundle, self.last_result)

        self.print_green(f"\nStatus: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")
            for artifact in self.last_result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")


async def run_shell(args: argparse.Namespace):
    shell = InteractiveShell(args.workspace_root, args.workspace_id, args.mode)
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
