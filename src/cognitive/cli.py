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
        self.workspace_root = Path(workspace_root)
        self.workspace_id = workspace_id
        self.mode = mode
        self.history: list[str] = []
        self.last_mission_id: str | None = None
        self.session_file = self.workspace_root / ".jeanbot" / "shell-session.json"
        self._load_session()

    def _load_session(self):
        if self.session_file.exists():
            try:
                data = json.loads(self.session_file.read_text(encoding="utf-8"))
                self.history = data.get("history", [])
                self.last_mission_id = data.get("last_mission_id")
            except Exception:
                pass

    def _save_session(self):
        self.session_file.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "history": self.history[-100:],  # Keep last 100
            "last_mission_id": self.last_mission_id,
        }
        self.session_file.write_text(json.dumps(data), encoding="utf-8")

    def _print_header(self, text: str):
        print(f"\n\033[96m\033[1m=== {text} ===\033[0m")

    def _print_status(self, label: str, value: str, color: str = "\033[0m"):
        print(f"\033[1m{label}:\033[0m {color}{value}\033[0m")

    async def run(self):
        try:
            import readline
            for cmd in self.history:
                readline.add_history(cmd)
        except ImportError:
            pass

        print(f"\033[96mJeanBot Interactive Shell\033[0m (mode: \033[93m{self.mode}\033[0m)")
        print(f"Workspace: {self.workspace_root} ({self.workspace_id})")
        print("Type 'help' for commands, 'exit' to quit.")

        while True:
            try:
                line = input("\n\033[1mjeanbot>\033[0m ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    break

                self.history.append(line)
                self._save_session()

                parts = line.split(maxsplit=1)
                cmd = parts[0].lower()
                args = parts[1] if len(parts) > 1 else ""

                if cmd == "help":
                    self._show_help()
                elif cmd == "history":
                    self._show_history()
                elif cmd == "list":
                    await self._list_missions()
                elif cmd == "inspect":
                    await self._inspect_mission(args)
                elif cmd == "view":
                    self._view_file(args)
                elif cmd == "refine":
                    await self._execute_mission(args, refine=True)
                else:
                    await self._execute_mission(line)

            except EOFError:
                break
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\033[91mError: {e}\033[0m")

        print("Goodbye!")

    def _show_help(self):
        print("\nAvailable commands:")
        print("  \033[1mhelp\033[0m               Show this help")
        print("  \033[1mlist\033[0m               List historical missions")
        print("  \033[1minspect <id>\033[0m       Inspect a mission's results")
        print("  \033[1mview <path>\033[0m        View an artifact or workspace file")
        print("  \033[1mhistory\033[0m            Show command history")
        print("  \033[1mrefine <text>\033[0m      Refine the last mission result")
        print("  \033[1mexit\033[0m | \033[1mquit\033[0m       Exit the shell")
        print("  \033[1m<objective>\033[0m        Execute a new mission")

    def _show_history(self):
        for i, cmd in enumerate(self.history, 1):
            print(f"  {i:3}  {cmd}")

    async def _list_missions(self):
        missions = self.service.list_missions()
        self._print_header("Missions")
        if not missions:
            print("No missions found.")
            return

        for m in missions:
            status_color = "\033[92m" if m["status"] == "completed" else "\033[93m"
            print(f"  \033[1m{m['id']}\033[0m | {status_color}{m['status']:10}\033[0m | {m['title']}")

    async def _inspect_mission(self, mission_id: str):
        if not mission_id:
            mission_id = self.last_mission_id
            if not mission_id:
                print("Usage: inspect <mission_id>")
                return

        try:
            result = self.service.load_mission_result(mission_id)
            res_data = result.get("result", {})
            self._print_header(f"Mission: {mission_id}")
            self._print_status("Title", result.get("mission", {}).get("title", "N/A"))
            self._print_status("Status", res_data.get("status", "unknown"))
            self._print_status("Summary", res_data.get("verification_summary", "N/A"))

            steps = res_data.get("step_reports", [])
            if steps:
                print("\n\033[1mSteps:\033[0m")
                for s in steps:
                    diag = s.get("diagnostics", {})
                    score = diag.get("overall_score", 0)
                    status = "✓" if diag.get("failure_class") == "none" else "✗"
                    print(f"  {status} {s['step_id']:15} | score: {score:.2f} | {s.get('summary', '')[:60]}...")

            artifacts = res_data.get("artifacts", [])
            if artifacts:
                print("\n\033[1mArtifacts:\033[0m")
                for a in artifacts:
                    print(f"  - {a['title']}: {a['path']}")
        except Exception as e:
            print(f"Failed to inspect mission: {e}")

    def _view_file(self, path_str: str):
        if not path_str:
            print("Usage: view <path>")
            return

        try:
            root = self.workspace_root.resolve()
            target = (root / path_str).resolve()

            if not target.is_relative_to(root):
                print(f"\033[91mAccess denied: {path_str} is outside workspace\033[0m")
                return

            if not target.exists():
                print(f"File not found: {path_str}")
                return

            self._print_header(f"Viewing: {path_str}")
            print(target.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"Failed to view file: {e}")

    async def _execute_mission(self, objective: str, refine: bool = False):
        if refine:
            if not self.last_mission_id:
                print("Nothing to refine. Run a mission first.")
                return
            try:
                prev = self.service.load_mission_result(self.last_mission_id)
                objective = (
                    f"Refine previous mission results based on: {objective}\n"
                    f"Previous summary: {prev.get('result', {}).get('verification_summary')}"
                )
            except Exception:
                pass

        mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        payload = {
            "mission_id": mission_id,
            "workspace_id": self.workspace_id,
            "title": f"Mission: {objective[:40]}...",
            "objective": objective,
            "mode": self.mode,
        }

        print(f"\n\033[93mExecuting mission: {mission_id}\033[0m")
        result = await self.service.execute_payload(payload)
        self.last_mission_id = mission_id
        self._save_session()

        status_color = "\033[92m" if result.status == "completed" else "\033[91m"
        self._print_status("Status", result.status, status_color)
        print(f"\033[1mSummary:\033[0m {result.verification_summary}")

        if result.artifacts:
            print(f"\033[1mArtifacts:\033[0m {len(result.artifacts)}")
            for artifact in result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")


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
