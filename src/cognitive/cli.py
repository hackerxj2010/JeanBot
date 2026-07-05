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
    CYAN = "\033[96m"
    BOLD = "\033[1m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RESET = "\033[0m"

    def __init__(self, workspace_root: str, workspace_id: str, mode: str):
        self.workspace_root = workspace_root
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(workspace_root=workspace_root, mode=mode)
        self.history: list[str] = []
        self.last_mission_id: str | None = None
        self.session_id = uuid.uuid4().hex[:8]
        self._load_session()

    def _session_path(self) -> Path:
        return Path(self.workspace_root) / ".jeanbot" / "shell-session.json"

    def _load_session(self):
        path = self._session_path()
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                self.history = data.get("command_history", [])
                self.last_mission_id = data.get("last_mission_id")
            except Exception:
                pass

    def _save_session(self):
        from .adapters import ensure_directory, utc_json
        path = self._session_path()
        ensure_directory(path.parent)
        data = {
            "command_history": self.history[-100:],  # Keep last 100
            "last_mission_id": self.last_mission_id,
            "updated_at": uuid.uuid4().hex, # Just for change detection in some environments if needed
        }
        path.write_text(utc_json(data), encoding="utf-8")

    def _print_header(self, text: str):
        print(f"{self.CYAN}{self.BOLD}{text}{self.RESET}")

    def _print_success(self, text: str):
        print(f"{self.GREEN}{text}{self.RESET}")

    def _print_warning(self, text: str):
        print(f"{self.YELLOW}{text}{self.RESET}")

    async def run(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            pass

        self._print_header(f"JeanBot interactive shell ({self.mode} mode)")
        print(f"Workspace: {self.workspace_root} ({self.workspace_id})")
        print("Type 'help' for commands, 'exit' to quit.")

        while True:
            try:
                line = input(f"\n{self.BOLD}jeanbot>{self.RESET} ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    break

                self.history.append(line)
                self._save_session()
                await self.handle_command(line)

            except EOFError:
                break
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                print(f"\nError: {e}")

    async def handle_command(self, line: str):
        parts = line.split()
        cmd = parts[0].lower() if parts else ""

        if cmd == "help":
            self._print_header("JeanBot Commands:")
            print(f"  {self.BOLD}help{self.RESET}              Show this help")
            print(f"  {self.BOLD}history{self.RESET}           Show command history")
            print(f"  {self.BOLD}missions{self.RESET}          List recent missions")
            print(f"  {self.BOLD}status <id>{self.RESET}       Show mission status and summary")
            print(f"  {self.BOLD}resume <id>{self.RESET}       Resume an existing mission")
            print(f"  {self.BOLD}artifacts <id>{self.RESET}    List artifacts for a mission")
            print(f"  {self.BOLD}view <path>{self.RESET}       View content of a file")
            print(f"  {self.BOLD}exit | quit{self.RESET}       Exit shell")
            print(f"  {self.BOLD}refine <text>{self.RESET}     Refine last result with feedback")
            print(f"  {self.BOLD}<objective>{self.RESET}       Plan and execute a new mission")
            return

        if cmd == "history":
            self._print_header("Command History:")
            for i, hcmd in enumerate(self.history, 1):
                print(f"  {i:3}  {hcmd}")
            return

        if cmd == "missions":
            missions = self.service.list_missions()
            self._print_header(f"Recent Missions in {self.workspace_root}:")
            if not missions:
                print("  No missions found.")
            for m in missions:
                status_color = self.GREEN if m["status"] == "completed" else self.YELLOW
                print(f"  {m['id']} : {status_color}{m['status']}{self.RESET} : {m['title']} ({m['updated_at']})")
            return

        if cmd == "status":
            if len(parts) < 2:
                print("Usage: status <mission_id>")
                return
            mid = parts[1]
            try:
                res = self.service.load_mission_result(mid)
                self._print_header(f"Mission Status: {mid}")
                print(f"  Title: {res.mission_id}")
                print(f"  Status: {res.status}")
                print(f"  Summary: {res.verification_summary}")
                print(f"  Gaps: {', '.join(res.gaps) if res.gaps else 'None'}")
                self.last_mission_id = mid
                self._save_session()
            except Exception as e:
                print(f"Error loading mission: {e}")
            return

        if cmd == "resume":
            if len(parts) < 2:
                print("Usage: resume <mission_id>")
                return
            mid = parts[1]
            try:
                payload = self.service.load_mission_payload(mid)
                self._print_header(f"Resuming Mission: {mid}")
                result = await self.service.execute_payload(payload)
                self.last_mission_id = result.mission_id
                self._save_session()
                print(f"\nStatus: {result.status}")
                print(f"Summary: {result.verification_summary}")
            except Exception as e:
                print(f"Error resuming mission: {e}")
            return

        if cmd == "artifacts":
            if len(parts) < 2:
                print("Usage: artifacts <mission_id>")
                return
            mid = parts[1]
            try:
                res = self.service.load_mission_result(mid)
                self._print_header(f"Artifacts for {mid}:")
                if not res.artifacts:
                    print("  No artifacts found.")
                for a in res.artifacts:
                    icon = "📄" if a.kind == "report" else "📝" if a.kind == "log" else "📦"
                    print(f"  {icon} {a.title} ({a.kind}): {a.path}")
            except Exception as e:
                print(f"Error loading artifacts: {e}")
            return

        if cmd == "view":
            if len(parts) < 2:
                print("Usage: view <path>")
                return
            target_path = Path(line[5:].strip())
            # Basic security check
            root_abs = Path(self.workspace_root).resolve()
            try:
                target_abs = target_path.resolve()
                if not str(target_abs).startswith(str(root_abs)):
                    # Try relative to workspace
                    target_abs = (root_abs / target_path).resolve()

                if not str(target_abs).startswith(str(root_abs)):
                    print(f"Access denied: {target_path} is outside workspace.")
                    return

                if not target_abs.exists():
                    print(f"File not found: {target_path}")
                    return

                self._print_header(f"Viewing: {target_path}")
                print(target_abs.read_text(encoding="utf-8"))
            except Exception as e:
                print(f"Error reading file: {e}")
            return

        if cmd == "refine" and len(parts) > 1:
            if not self.last_mission_id:
                print("Nothing to refine. Run a mission first.")
                return
            feedback = " ".join(parts[1:])
            try:
                last_result = self.service.load_mission_result(self.last_mission_id)
                objective = (
                    f"Refine previous mission results based on: {feedback}\n"
                    f"Previous summary: {last_result.verification_summary}"
                )
                title = f"Refinement: {feedback[:30]}..."
            except Exception as e:
                print(f"Error loading last mission: {e}")
                return
        else:
            objective = line
            title = f"Mission: {line[:30]}..."

        mission_id = f"shell-{self.session_id}-{uuid.uuid4().hex[:6]}"
        payload = {
            "mission_id": mission_id,
            "workspace_id": self.workspace_id,
            "title": title,
            "objective": objective,
            "mode": self.mode,
        }

        print(f"Executing: {title}")
        result = await self.service.execute_payload(payload)
        self.last_mission_id = result.mission_id
        self._save_session()

        print(f"\nStatus: {result.status}")
        print(f"Summary: {result.verification_summary}")
        if result.artifacts:
            print(f"Artifacts: {len(result.artifacts)}")
            for artifact in result.artifacts:
                print(f"  - {artifact.title}: {artifact.path}")


async def run_command(args: argparse.Namespace) -> dict:
    if args.command == "write-template":
        service = MissionExecutorService(workspace_root=".")
        path = service.write_payload_template(args.output)
        return {"command": "write-template", "output": str(Path(path))}

    if args.command == "shell":
        shell = InteractiveShell(
            workspace_root=args.workspace_root,
            workspace_id=args.workspace_id,
            mode=args.mode,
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
