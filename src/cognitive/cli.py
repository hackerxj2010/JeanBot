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
        self.workspace_root = Path(workspace_root).absolute()
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(workspace_root=str(self.workspace_root), mode=mode)
        self.last_result = None
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        self.history: list[str] = []
        self.step_statuses: dict[str, str] = {}

    def _on_step_update(self, step_id: str, status: str):
        self.step_statuses[step_id] = status
        color = ""
        if status == "started":
            color = "\033[94m"  # Blue
        elif status == "completed":
            color = "\033[92m"  # Green
        elif status == "failed":
            color = "\033[91m"  # Red

        print(f"  {color}[{status.upper()}]\033[0m {step_id}")

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show status of the last mission")
        print("  plan              Show the current mission plan")
        print("  artifacts         List artifacts from the last mission")
        print("  view <path>       View a file within the workspace")
        print("  resume <id>       Resume a previous mission by ID")
        print("  refine <feedback> Refine the last mission result with feedback")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def show_status(self):
        if not self.last_result:
            print("No mission has been executed yet.")
            return
        print(f"Mission: {self.last_result.mission_id}")
        print(f"Status: {self.last_result.status}")
        print(f"Verification: {self.last_result.verification_summary}")
        print(f"Steps: {len(self.last_result.step_reports)}")
        for report in self.last_result.step_reports:
            status = "✓" if report.diagnostics and report.diagnostics.failure_class == "none" else "✗"
            print(f"  {status} {report.step_id}")

    def show_plan(self):
        if not self.last_result:
            # We don't have a record of the plan in MissionRunResult directly in a clean way
            # without re-loading the payload. But we can show steps from reports.
            print("No active mission plan. Run a mission first.")
            return
        print(f"Current Plan for {self.last_result.mission_id}:")
        for report in self.last_result.step_reports:
            print(f"  - {report.step_id}: {report.summary}")

    def list_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found.")
            return
        print(f"Artifacts ({len(self.last_result.artifacts)}):")
        for artifact in self.last_result.artifacts:
            print(f"  - {artifact.title}: {artifact.path} ({artifact.kind})")

    def handle_view(self, path_str: str):
        try:
            # Simple path sandboxing
            target_path = Path(path_str)
            if not target_path.is_absolute():
                target_path = (self.workspace_root / target_path).resolve()
            else:
                target_path = target_path.resolve()

            if not str(target_path).startswith(str(self.workspace_root)):
                print(f"Error: Path {path_str} is outside of workspace root.")
                return

            if not target_path.exists():
                print(f"Error: Path {path_str} does not exist.")
                return

            if target_path.is_dir():
                print(f"Directory: {path_str}")
                for p in sorted(target_path.iterdir()):
                    suffix = "/" if p.is_dir() else ""
                    print(f"  {p.name}{suffix}")
                return

            # File size limit: 1MB
            if target_path.stat().st_size > 1024 * 1024:
                print(f"Error: File {path_str} is too large (>1MB).")
                return

            # Check if binary
            content = target_path.read_bytes()
            if b"\x00" in content:
                print(f"Error: File {path_str} appears to be binary.")
                return

            print(f"--- {path_str} ---")
            print(content.decode("utf-8", errors="replace"))
            print("-" * (len(path_str) + 8))

        except Exception as e:
            print(f"Error viewing path: {e}")

    async def handle_resume(self, mission_id: str):
        try:
            mission_dir = self.workspace_root / ".jeanbot" / "missions" / mission_id
            payload_path = mission_dir / "mission-payload.json"
            if not payload_path.exists():
                print(f"Error: Mission {mission_id} not found or has no payload.")
                return

            print(f"Resuming mission: {mission_id}")
            payload = json.loads(payload_path.read_text(encoding="utf-8"))
            self.mission_id = mission_id
            self.step_statuses = {}
            self.last_result = await self.service.execute_payload(
                payload, on_step_update=self._on_step_update
            )

            print(f"\nStatus: {self.last_result.status}")
            print(f"Summary: {self.last_result.verification_summary}")
        except Exception as e:
            print(f"Error resuming mission: {e}")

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

                if line.lower() == "help":
                    self.show_help()
                    continue
                if line.lower() == "history":
                    self.show_history()
                    continue
                if line.lower() == "status":
                    self.show_status()
                    continue
                if line.lower() == "plan":
                    self.show_plan()
                    continue
                if line.lower() == "artifacts":
                    self.list_artifacts()
                    continue

                if line.lower().startswith("view "):
                    self.handle_view(line[5:].strip())
                    continue

                if line.lower().startswith("resume "):
                    await self.handle_resume(line[7:].strip())
                    continue

                if line.lower().startswith("refine "):
                    if not self.last_result:
                        print("Nothing to refine. Run a mission first.")
                        continue
                    feedback = line[7:].strip()
                    objective = (
                        f"Refine previous mission results based on: {feedback}\n"
                        f"Previous summary: {self.last_result.verification_summary}"
                    )
                    title = f"Refinement: {feedback[:30]}..."
                else:
                    objective = line
                    title = f"Mission: {line[:30]}..."

                payload = {
                    "mission_id": self.mission_id,
                    "workspace_id": self.workspace_id,
                    "title": title,
                    "objective": objective,
                    "mode": self.mode,
                }

                print(f"Executing: {title}")
                self.step_statuses = {}
                self.last_result = await self.service.execute_payload(
                    payload, on_step_update=self._on_step_update
                )

                print(f"\nStatus: {self.last_result.status}")
                print(f"Summary: {self.last_result.verification_summary}")

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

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
