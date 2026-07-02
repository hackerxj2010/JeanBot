from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from .executor import MissionArtifact, MissionRunResult, StepExecutionRecord
from .service import MissionExecutorService


class InteractiveShell:
    BOLD = "\033[1m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    CYAN = "\033[96m"
    RESET = "\033[0m"

    def __init__(self, workspace_root: str, workspace_id: str, mode: str = "local"):
        self.workspace_root = Path(workspace_root)
        self.workspace_id = workspace_id
        self.mode = mode
        self.service = MissionExecutorService(workspace_root=str(self.workspace_root), mode=self.mode)
        self.last_result = None
        self.mission_id = f"shell-{uuid.uuid4().hex[:8]}"
        self.history: list[str] = []
        self.session_file = self.workspace_root / ".jeanbot" / "shell-session.json"
        self.load_session()

    def load_session(self):
        if self.session_file.exists():
            try:
                data = json.loads(self.session_file.read_text(encoding="utf-8"))
                self.history = data.get("command_history", [])
                self.mission_id = data.get("last_mission_id", self.mission_id)
            except Exception:
                pass

    def save_session(self):
        try:
            self.session_file.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "last_mission_id": self.mission_id,
                "command_history": self.history,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            self.session_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _print_header(self, text: str):
        print(f"\n{self.BOLD}{self.CYAN}{text}{self.RESET}")

    def _print_error(self, text: str):
        print(f"{self.RED}Error: {text}{self.RESET}")

    async def run(self):
        try:
            import readline  # Enable history and line editing
        except ImportError:
            pass

        print(f"{self.BOLD}JeanBot interactive shell ({self.mode} mode){self.RESET}")
        print(f"Workspace: {self.workspace_root} ({self.workspace_id})")
        print("Type 'exit' or 'quit' to end session. Type 'help' for commands.")

        while True:
            try:
                line = input(f"\n{self.GREEN}jeanbot>{self.RESET} ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit"):
                    break

                self.history.append(line)
                self.save_session()

                if line.lower() == "help":
                    print(f"{self.BOLD}Commands:{self.RESET}")
                    print("  help              Show this help")
                    print("  history           Show command history")
                    print("  status            Show current mission status")
                    print("  plan              Show current mission plan")
                    print("  artifacts         List mission artifacts")
                    print("  view <path>       View artifact content")
                    print("  resume            Resume the last session mission")
                    print("  exit | quit       Exit shell")
                    print("  <objective>       Plan and execute a mission")
                    print("  refine <feedback> Refine the last mission result with feedback")
                    continue

                if line.lower() == "history":
                    for i, cmd in enumerate(self.history, 1):
                        print(f"  {i:3}  {cmd}")
                    continue

                if line.lower() == "status":
                    if not self.last_result:
                        self._print_error("No active mission. Run a mission first.")
                        continue
                    metrics = self.last_result.metrics
                    self._print_header(f"Mission Status: {self.mission_id}")
                    print(f"  Status: {self.GREEN if self.last_result.status == 'completed' else self.YELLOW}{self.last_result.status}{self.RESET}")
                    print(f"  Steps: {metrics.get('completed_steps', 0)}/{metrics.get('total_steps', 0)}")
                    print(f"  Average Score: {metrics.get('average_score', 0):.2f}")
                    print(f"  Artifacts: {metrics.get('total_artifacts', 0)}")
                    print(f"  Summary: {self.last_result.verification_summary}")
                    continue

                if line.lower() == "plan":
                    mission_run_path = self.workspace_root / ".jeanbot" / "missions" / self.mission_id / "mission-run.json"
                    if not mission_run_path.exists():
                        self._print_error(f"Plan for {self.mission_id} not found.")
                        continue
                    try:
                        data = json.loads(mission_run_path.read_text(encoding="utf-8"))
                        steps = data.get("result", {}).get("step_reports", [])
                        self._print_header(f"Mission Plan: {self.mission_id}")
                        for step in steps:
                            step_id = step.get("step_id")
                            diag = step.get("diagnostics", {})
                            success = diag.get("failure_class") == "none"
                            icon = "✓" if success else "✗"
                            color = self.GREEN if success else self.RED
                            print(f"  {color}{icon}{self.RESET} {step_id}")
                    except Exception as e:
                        self._print_error(f"Failed to load plan: {e}")
                    continue

                if line.lower() == "artifacts":
                    if not self.last_result or not self.last_result.artifacts:
                        self._print_error("No artifacts found.")
                        continue
                    self._print_header(f"Mission Artifacts: {self.mission_id}")
                    icons = {"report": "📄", "log": "📝", "data": "📦"}
                    for artifact in self.last_result.artifacts:
                        icon = icons.get(artifact.kind, "📄")
                        print(f"  {icon} {self.BOLD}{artifact.title}{self.RESET}")
                        print(f"    Path: {artifact.path}")
                    continue

                if line.lower().startswith("view "):
                    path_str = line[5:].strip()
                    try:
                        root_abs = self.workspace_root.resolve()
                        target_path = (self.workspace_root / path_str).resolve()
                        try:
                            target_path.relative_to(root_abs)
                        except ValueError:
                            self._print_error("Access denied: path is outside workspace.")
                            continue

                        if target_path.is_file():
                            self._print_header(f"Viewing: {path_str}")
                            print(target_path.read_text(encoding="utf-8"))
                        else:
                            self._print_error(f"File not found: {path_str}")
                    except Exception as e:
                        self._print_error(str(e))
                    continue

                if line.lower() == "resume":
                    mission_run_path = self.workspace_root / ".jeanbot" / "missions" / self.mission_id / "mission-run.json"
                    if not mission_run_path.exists():
                        self._print_error(f"No mission state found for {self.mission_id} to resume.")
                        continue
                    try:
                        data = json.loads(mission_run_path.read_text(encoding="utf-8"))
                        res = data.get("result", {})

                        artifacts = [
                            MissionArtifact(
                                id=a["id"],
                                kind=a["kind"],
                                title=a["title"],
                                path=a["path"],
                                created_at=a["created_at"],
                                metadata=a.get("metadata", {}),
                            )
                            for a in res.get("artifacts", [])
                        ]

                        step_reports = [
                            StepExecutionRecord(
                                step_id=s["step_id"],
                                started_at=s["started_at"],
                                attempts=s.get("attempts", 1),
                                summary=s.get("summary", ""),
                                diagnostics=None, # Diagnostics reconstruction omitted for brevity
                            )
                            for s in res.get("step_reports", [])
                        ]

                        self.last_result = MissionRunResult(
                            mission_id=res["mission_id"],
                            status=res["status"],
                            execution_mode=res["execution_mode"],
                            verification_summary=res["verification_summary"],
                            outputs=res.get("outputs", {}),
                            memory_updates=res.get("memory_updates", []),
                            step_reports=step_reports,
                            artifacts=artifacts,
                            metrics=res.get("metrics", {}),
                            gaps=res.get("gaps", []),
                            decision_log=res.get("decision_log", []),
                            started_at=res["started_at"],
                            finished_at=res["finished_at"],
                        )
                        self._print_header(f"Resumed mission: {self.mission_id}")
                        print(f"Status: {self.last_result.status}")
                        print(f"Summary: {self.last_result.verification_summary}")
                    except Exception as e:
                        self._print_error(f"Failed to resume: {e}")
                    continue

                if line.lower().startswith("refine "):
                    if not self.last_result:
                        self._print_error("Nothing to refine. Run a mission first.")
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

                self._print_header(f"Executing: {title}")
                self.last_result = await self.service.execute_payload(payload)

                status_color = self.GREEN if self.last_result.status == "completed" else self.YELLOW
                print(f"\nStatus: {status_color}{self.last_result.status}{self.RESET}")
                print(f"Summary: {self.last_result.verification_summary}")

                if self.last_result.artifacts:
                    print(f"Artifacts: {len(self.last_result.artifacts)}")
                    for artifact in self.last_result.artifacts:
                        print(f"  - {artifact.title}: {artifact.path}")

            except EOFError:
                print("\nExiting...")
                break
            except KeyboardInterrupt:
                print("\nInterrupt received, type 'exit' to quit.")
            except Exception as e:
                self._print_error(str(e))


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


async def run_shell(args: argparse.Namespace):
    shell = InteractiveShell(
        workspace_root=args.workspace_root,
        workspace_id=args.workspace_id,
        mode=args.mode,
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
