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


def colorize(text: str, color_code: str) -> str:
    return f"\033[{color_code}m{text}\033[0m"


class InteractiveShell:
    def __init__(self, workspace_root: str, workspace_id: str, mode: str):
        self.workspace_root = workspace_root
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(
            workspace_root=workspace_root,
            mode=mode,
            on_step_update=self._on_step_update,
        )
        self.last_result = None
        self.history: list[str] = []
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"

    def _on_step_update(self, step_id: str, status: str):
        color = "34" if status == "running" else "32"
        print(f"  [{colorize(status.upper(), color)}] {step_id}")

    async def run(self):
        try:
            import readline
        except ImportError:
            pass

        print(colorize(f"JeanBot interactive shell ({self.mode} mode)", "1;36"))
        print(f"Workspace: {self.workspace_root} ({self.workspace_id})")
        print("Type 'help' for commands.")

        while True:
            try:
                try:
                    line = input(colorize("\njeanbot> ", "1;32")).strip()
                except EOFError:
                    print("\nExiting.")
                    break

                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    break

                self.history.append(line)

                if line.lower() == "help":
                    self._show_help()
                    continue

                if line.lower() == "history":
                    for i, cmd in enumerate(self.history, 1):
                        print(f"  {i:3}  {cmd}")
                    continue

                if line.lower() == "status":
                    await self._cmd_status()
                    continue

                if line.lower() == "plan":
                    self._cmd_plan()
                    continue

                if line.lower() == "artifacts":
                    self._cmd_artifacts()
                    continue

                if line.lower().startswith("view "):
                    self._cmd_view(line[5:].strip())
                    continue

                if line.lower().startswith("refine "):
                    await self._handle_mission(line[7:].strip(), is_refinement=True)
                else:
                    await self._handle_mission(line)

            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(colorize(f"\nError: {e}", "31"))

    def _show_help(self):
        print("Commands:")
        print(f"  {colorize('help', '33'):18} Show this help")
        print(f"  {colorize('status', '33'):18} Show current/last mission status")
        print(f"  {colorize('plan', '33'):18} Show the current mission plan")
        print(f"  {colorize('artifacts', '33'):18} List produced artifacts")
        print(f"  {colorize('view <path>', '33'):18} View artifact content")
        print(f"  {colorize('history', '33'):18} Show command history")
        print(f"  {colorize('refine <text>', '33'):18} Refine last mission with feedback")
        print(f"  {colorize('exit | quit', '33'):18} Exit shell")
        print(f"  {colorize('<objective>', '33'):18} Plan and execute a new mission")

    async def _handle_mission(self, text: str, is_refinement: bool = False):
        if is_refinement:
            if not self.last_result:
                print(colorize("Nothing to refine. Run a mission first.", "31"))
                return
            objective = (
                f"Refine previous mission results based on: {text}\n"
                f"Previous summary: {self.last_result.verification_summary}"
            )
            title = f"Refinement: {text[:30]}..."
        else:
            objective = text
            title = f"Mission: {text[:30]}..."

        payload = {
            "mission_id": self.mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(colorize(f"\nPlanning: {title}", "1;34"))
        bundle = self.service.plan_mission(payload)

        print("\nProposed Plan:")
        for step in bundle.record.plan.steps:
            print(f"  - [{step.capability}] {step.title}: {step.description}")

        confirm = input(colorize("\nExecute this plan? [Y/n] ", "1;33")).strip().lower()
        if confirm and confirm != 'y':
            print("Execution cancelled.")
            return

        print(colorize("\nExecuting...", "1;34"))
        self.last_result = await self.service.execute_bundle(bundle)

        print(f"\nStatus: {colorize(self.last_result.status.upper(), '1;32' if self.last_result.status == 'completed' else '1;31')}")
        print(f"Summary: {self.last_result.verification_summary}")
        if self.last_result.artifacts:
            print(f"Artifacts: {len(self.last_result.artifacts)}")

    async def _cmd_status(self):
        m_id = self.service.get_last_mission_id()
        if not m_id:
            print("No missions found.")
            return

        state = self.service.get_mission_state(m_id)
        if not state:
            print(f"Could not retrieve state for mission {m_id}")
            return

        res = state["result"]
        print(f"\nMission: {state['mission']['title']} ({m_id})")
        print(f"Status: {colorize(res['status'].upper(), '1;32' if res['status'] == 'completed' else '1;31')}")
        print(f"Summary: {res['verification_summary']}")

        steps = res.get("step_reports", [])
        print(f"\nSteps ({len(steps)}):")
        for s in steps:
            diag = s.get("diagnostics")
            score = f"score={diag['overall_score']:.2f}" if diag else ""
            print(f"  - {s['step_id']}: {score}")

    def _cmd_plan(self):
        if not self.last_result:
            print("No active mission plan.")
            return
        # In a real shell, we might want to reload from disk or keep the last bundle
        print(f"\nLast Mission: {self.mission_id}")
        # Note: self.last_result doesn't have the full plan object directly in the same way bundle does
        # but we can list step reports which reflect the plan
        for report in self.last_result.step_reports:
            print(f"  - {report.step_id}: {report.summary[:100]}...")

    def _cmd_artifacts(self):
        if not self.last_result or not self.last_result.artifacts:
            print("No artifacts found for the last mission.")
            return

        print(f"\nArtifacts ({len(self.last_result.artifacts)}):")
        for a in self.last_result.artifacts:
            print(f"  - {colorize(a.title, '36')}: {a.path}")

    def _cmd_view(self, path: str):
        p = Path(path)
        if not p.exists():
            # Try relative to workspace
            p = Path(self.workspace_root) / path

        if not p.exists():
            print(colorize(f"File not found: {path}", "31"))
            return

        if p.is_dir():
            print(f"Contents of {path}:")
            for item in p.iterdir():
                print(f"  {'[DIR]' if item.is_dir() else '     '} {item.name}")
        else:
            print(colorize(f"\n--- {p.name} ---", "1"))
            print(p.read_text(encoding="utf-8"))
            print(colorize("--- End of file ---", "1"))


async def run_shell(args: argparse.Namespace):
    shell = InteractiveShell(
        workspace_root=args.workspace_root,
        workspace_id=args.workspace_id,
        mode=args.mode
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
