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
        self.service = MissionExecutorService(workspace_root=workspace_root, mode=mode)
        self.workspace_root = workspace_root
        self.workspace_id = workspace_id
        self.mode = mode
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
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
            self.show_help()
        elif cmd == "history":
            self.show_history()
        elif cmd == "status":
            self.handle_status()
        elif cmd == "plan":
            self.handle_plan()
        elif cmd == "artifacts":
            self.handle_artifacts()
        elif cmd == "view" and len(cmd_parts) > 1:
            self.handle_view(" ".join(cmd_parts[1:]))
        elif cmd == "resume" and len(cmd_parts) > 1:
            await self.handle_resume(cmd_parts[1])
        elif cmd == "refine" and len(cmd_parts) > 1:
            await self.handle_refine(" ".join(cmd_parts[1:]))
        elif cmd in ("refine", "resume"):
            print(f"Usage: {cmd} <{'feedback' if cmd == 'refine' else 'mission_id'}>")
        else:
            await self.handle_mission(line)

    def show_help(self):
        print("Commands:")
        print("  help              Show this help")
        print("  history           Show command history")
        print("  status            Show current mission status")
        print("  plan              Show mission plan and progress")
        print("  artifacts         List generated artifacts")
        print("  view <path>       View file or artifact content")
        print("  resume <id>       Resume mission from persisted state")
        print("  exit | quit       Exit shell")
        print("  <objective>       Plan and execute a mission")
        print("  refine <feedback> Refine the last mission result with feedback")

    def show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    def handle_status(self):
        if not self.last_result:
            print("No active mission.")
            return
        print(f"Mission ID: {self.last_result.mission_id}")
        print(f"Status: {self.last_result.status}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.metrics:
            print("Metrics:")
            for k, v in self.last_result.metrics.items():
                print(f"  - {k}: {v}")

    def handle_plan(self):
        if not self.last_result:
            print("No active mission.")
            return

        mission_dir = Path(self.workspace_root) / ".jeanbot" / "missions" / self.last_result.mission_id
        payload_path = mission_dir / "mission-payload.json"

        steps = []
        if payload_path.exists():
            payload = json.loads(payload_path.read_text(encoding="utf-8"))
            steps = payload.get("steps", [])

        if not steps:
            print(f"Plan (Mission ID: {self.last_result.mission_id}):")
            for report in self.last_result.step_reports:
                score = f" (score: {report.diagnostics.overall_score:.2f})" if report.diagnostics else ""
                print(f"  - {report.step_id}: COMPLETED{score}")
            return

        print(f"Plan (Mission ID: {self.last_result.mission_id}):")
        report_map = {r.step_id: r for r in self.last_result.step_reports}
        for step in steps:
            step_id = step.get("id")
            status = step.get("status", "pending").upper()
            report = report_map.get(step_id)
            score = f" (score: {report.diagnostics.overall_score:.2f})" if report and report.diagnostics else ""
            print(f"  - {step_id}: {status}{score}")

    def handle_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found.")
            return
        print(f"Artifacts ({len(self.last_result.artifacts)}):")
        for artifact in self.last_result.artifacts:
            print(f"  - [{artifact.kind}] {artifact.title}: {artifact.path}")

    def handle_view(self, path: str):
        # Security and UX checks
        try:
            base = Path(self.workspace_root).resolve()
            target = (base / path).resolve()

            if not str(target).startswith(str(base)):
                print(f"Error: Path escapes workspace root: {path}")
                return

            if not target.exists():
                print(f"Error: File not found: {path}")
                return

            if not target.is_file():
                print(f"Error: Not a file: {path}")
                return

            if target.stat().st_size > 1024 * 1024:
                print(f"Error: File too large to view (limit 1MB): {path}")
                return

            content = target.read_bytes()
            if b"\x00" in content:
                print(f"Error: Binary file detected: {path}")
                return

            print(f"--- Content of {path} ---")
            print(content.decode("utf-8", errors="replace"))
            print("--- End of Content ---")
        except Exception as e:
            print(f"Error reading file: {e}")

    async def handle_resume(self, mission_id: str):
        print(f"Attempting to resume mission: {mission_id}")
        # To resume, we load the payload which should contain the state if persisted
        mission_dir = Path(self.workspace_root) / ".jeanbot" / "missions" / mission_id
        payload_path = mission_dir / "mission-payload.json"
        if not payload_path.exists():
            print(f"Error: Mission payload not found for {mission_id}")
            return

        payload = json.loads(payload_path.read_text(encoding="utf-8"))
        payload["mode"] = self.mode  # Use current shell mode
        self.mission_id = mission_id

        # Build bundle and execute with callback for real-time progress during resume if needed
        async def on_step_update(step_id: str, status: str, data: dict):
            OKBLUE = "\033[94m"
            OKGREEN = "\033[92m"
            FAIL = "\033[91m"
            ENDC = "\033[0m"
            if status == "started":
                print(f"  {OKBLUE}STARTED{ENDC}   {step_id}: {data.get('title', '')}")
            elif status == "completed":
                score = data.get("score", 0.0)
                print(f"  {OKGREEN}COMPLETED{ENDC} {step_id}: {data.get('title', '')} (score: {score:.2f})")
            elif status == "failed":
                print(f"  {FAIL}FAILED{ENDC}    {step_id}: {data.get('title', '')} - {data.get('error', '')}")

        bundle = self.service.build_bundle(payload)
        # Check if mission is already complete
        all_complete = all(s.status == "completed" for s in bundle.record.plan.steps) if bundle.record.plan else False

        if all_complete:
            print(f"Mission {mission_id} is already completed.")
            # We can still finalize/build a result from persisted state
            self.last_result = await bundle.executor.execute(
                bundle.record, bundle.context, on_step_update=on_step_update
            )
        else:
            self.last_result = await bundle.executor.execute(
                bundle.record, bundle.context, on_step_update=on_step_update
            )

        self.service._persist_run_summary(bundle, self.last_result)
        print(f"Resumed mission {mission_id}. Status: {self.last_result.status}")

    async def handle_refine(self, feedback: str):
        if not self.last_result:
            print("Nothing to refine. Run a mission first.")
            return
        objective = (
            f"Refine previous mission results based on: {feedback}\n"
            f"Previous summary: {self.last_result.verification_summary}"
        )
        title = f"Refinement: {feedback[:30]}..."
        # Reset mission_id for refinement to avoid "already completed" resume logic if it was used
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        await self.handle_mission(objective, title)

    async def handle_mission(self, objective: str, title: str | None = None):
        if title is None:
            title = f"Mission: {objective[:30]}..."

        async def on_step_update(step_id: str, status: str, data: dict):
            # ANSI Colors
            OKBLUE = "\033[94m"
            OKGREEN = "\033[92m"
            FAIL = "\033[91m"
            ENDC = "\033[0m"

            if status == "started":
                print(f"  {OKBLUE}STARTED{ENDC}   {step_id}: {data.get('title', '')}")
            elif status == "completed":
                score = data.get("score", 0.0)
                print(f"  {OKGREEN}COMPLETED{ENDC} {step_id}: {data.get('title', '')} (score: {score:.2f})")
            elif status == "failed":
                print(f"  {FAIL}FAILED{ENDC}    {step_id}: {data.get('title', '')} - {data.get('error', '')}")

        payload = {
            "mission_id": self.mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(f"Executing: {title}")
        bundle = self.service.build_bundle(payload)
        self.last_result = await bundle.executor.execute(
            bundle.record, bundle.context, on_step_update=on_step_update
        )
        self.service._persist_run_summary(bundle, self.last_result)

        print(f"\nStatus: {self.last_result.status}")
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
