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
    shell_parser.add_argument(
        "--workspace-id", default="workspace-interactive", help="Workspace ID"
    )
    shell_parser.add_argument(
        "--mode", choices=["local", "live"], default="local", help="Execution mode"
    )

    return parser


class InteractiveShell:
    def __init__(self, workspace_root: str, workspace_id: str, mode: str):
        self.workspace_root = Path(workspace_root).absolute()
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(workspace_root=workspace_root, mode=mode)
        self.last_result = None
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        self.history: list[str] = []
        self.colors = {
            "header": "\033[95m",
            "blue": "\033[94m",
            "cyan": "\033[96m",
            "green": "\033[92m",
            "warning": "\033[93m",
            "fail": "\033[91m",
            "endc": "\033[0m",
            "bold": "\033[1m",
            "underline": "\033[4m",
        }

    def print_color(self, text: str, color: str):
        print(f"{self.colors.get(color, '')}{text}{self.colors['endc']}")

    def on_step_update(self, step_id: str, status: str, title: str):
        if status == "started":
            self.print_color(f"  [>] {step_id}: {title}...", "blue")
        elif status == "completed":
            self.print_color(f"  [+] {step_id}: {title} completed", "green")
        elif status == "failed":
            self.print_color(f"  [!] {step_id}: {title} failed", "fail")

    async def handle_resume(self, mission_id: str):
        try:
            payload = self.service.get_mission_payload(mission_id)
            self.mission_id = mission_id
            self.print_color(f"Resuming mission: {mission_id}", "cyan")
            self.print_color(f"Objective: {payload['objective']}", "bold")

            # Update history to reflect this resumption
            self.history.append(f"resume {mission_id}")

            # Re-execute or inspect based on status
            print(f"Executing: {payload['title']} (Resumed)")
            bundle = self.service.build_bundle(payload)
            self.last_result = await bundle.executor.execute(
                bundle.record, bundle.context, on_step_update=self.on_step_update
            )
            self.service._persist_run_summary(bundle, self.last_result)
            self._print_result_summary()
        except Exception as e:
            self.print_color(f"Failed to resume: {e}", "fail")

    def _print_result_summary(self):
        if not self.last_result:
            return

        status_color = "green" if self.last_result.status == "completed" else "fail"
        self.print_color(f"\nStatus: {self.last_result.status}", status_color)
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")
            for artifact in self.last_result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")

    def handle_status(self):
        if not self.last_result:
            print("No active mission. Type an objective to start one.")
            return

        self.print_color(f"Mission: {self.mission_id}", "cyan")
        self._print_result_summary()

    def handle_plan(self):
        if not self.last_result:
            print("No active mission.")
            return

        print(f"Plan for {self.mission_id}:")
        # We need to get the latest payload to see the steps
        try:
            payload = self.service.get_mission_payload(self.mission_id)
            for step in payload.get("steps", []):
                status = step.get("status", "pending")
                color = "green" if status == "completed" else "blue" if status == "running" else "endc"
                self.print_color(f"  {step['id']}: {step['title']} ({status})", color)
        except Exception as e:
            print(f"Could not retrieve plan: {e}")

    def handle_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found.")
            return

        print(f"Artifacts for {self.mission_id}:")
        for artifact in self.last_result.artifacts:
            print(f"  - {artifact.kind:10} | {artifact.title:30} | {artifact.path}")

    def handle_view(self, path_str: str):
        try:
            target_path = (self.workspace_root / path_str).resolve()
            if not str(target_path).startswith(str(self.workspace_root)):
                self.print_color("Error: Access denied (path traversal blocked)", "fail")
                return

            if not target_path.exists():
                self.print_color(f"Error: File not found: {path_str}", "fail")
                return

            if target_path.is_dir():
                print(f"Directory: {path_str}")
                for item in sorted(target_path.iterdir()):
                    suffix = "/" if item.is_dir() else ""
                    print(f"  {item.name}{suffix}")
                return

            # File size check
            if target_path.stat().st_size > 1024 * 1024:
                self.print_color("Error: File too large to view (max 1MB)", "fail")
                return

            content = target_path.read_bytes()
            if b"\x00" in content:
                self.print_color("Binary file detected, skipping preview.", "warning")
                return

            print(f"--- Viewing: {path_str} ---")
            print(content.decode("utf-8", errors="replace"))
            print("--- End of File ---")

        except Exception as e:
            self.print_color(f"Error viewing file: {e}", "fail")

    async def run(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            pass

        self.print_color(f"JeanBot interactive shell ({self.mode} mode)", "header")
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

                if line.lower() == "help":
                    print("Commands:")
                    print("  help              Show this help")
                    print("  status            Show last mission status")
                    print("  plan              Show mission plan and progress")
                    print("  artifacts         List mission artifacts")
                    print("  view <path>       View a file in the workspace")
                    print("  history           Show command history")
                    print("  resume <id>       Resume a previous mission")
                    print("  exit | quit       Exit shell")
                    print("  <objective>       Plan and execute a new mission")
                    print("  refine <feedback> Refine the last mission result with feedback")
                    continue

                if line.lower() == "history":
                    for i, cmd in enumerate(self.history, 1):
                        print(f"  {i:3}  {cmd}")
                    continue

                if line.lower() == "status":
                    self.handle_status()
                    continue

                if line.lower() == "plan":
                    self.handle_plan()
                    continue

                if line.lower() == "artifacts":
                    self.handle_artifacts()
                    continue

                if line.lower().startswith("view "):
                    self.handle_view(line[5:].strip())
                    continue

                if line.lower().startswith("resume "):
                    await self.handle_resume(line[7:].strip())
                    continue

                if line.lower().startswith("refine "):
                    if not self.last_result:
                        self.print_color("Nothing to refine. Run a mission first.", "warning")
                        continue
                    feedback = line[7:].strip()
                    objective = (
                        f"Refine previous mission results based on: {feedback}\n"
                        f"Previous summary: {self.last_result.verification_summary}"
                    )
                    title = f"Refinement: {feedback[:30]}..."
                    # We keep the same mission_id for refinement to keep state?
                    # Or new ID but same workspace.
                else:
                    objective = line
                    title = f"Mission: {line[:30]}..."
                    self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"

                payload = {
                    "mission_id": self.mission_id,
                    "workspace_id": self.workspace_id,
                    "title": title,
                    "objective": objective,
                    "mode": self.mode,
                }

                self.print_color(f"Executing: {title}", "bold")
                bundle = self.service.build_bundle(payload)
                self.last_result = await bundle.executor.execute(
                    bundle.record, bundle.context, on_step_update=self.on_step_update
                )
                self.service._persist_run_summary(bundle, self.last_result)

                self._print_result_summary()

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                self.print_color(f"\nError: {e}", "fail")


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
