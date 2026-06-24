from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from src.cognitive.cli import InteractiveShell
from src.cognitive.service import MissionRunResult

class InteractiveShellTests(unittest.IsolatedAsyncioTestCase):
    async def test_shell_initialize_recovery(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            workspace = Path(tmpdir)
            # Setup session file
            mission_id = "test-mission-123"
            session_data = {
                "history": ["help", "status"],
                "last_mission_id": mission_id
            }
            jeanbot_dir = workspace / ".jeanbot"
            jeanbot_dir.mkdir()
            session_file = jeanbot_dir / "shell-session.json"
            session_file.write_text(json.dumps(session_data))

            # Mock reconstruct_run_result
            with patch("src.cognitive.service.MissionExecutorService.reconstruct_run_result") as mock_recon:
                mock_recon.return_value = MagicMock(spec=MissionRunResult)

                shell = InteractiveShell(workspace_root=str(workspace))
                await shell.initialize()

                self.assertEqual(shell.history, ["help", "status"])
                self.assertEqual(shell.last_mission_id, mission_id)
                self.assertIsNotNone(shell.last_result)
                mock_recon.assert_called_once_with(mission_id)

    async def test_shell_dispatch_help(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            shell = InteractiveShell(workspace_root=tmpdir)
            with patch("builtins.print") as mock_print:
                handled = await shell.dispatch_command("help")
                self.assertTrue(handled)
                # Check if some expected help text was printed
                self.assertTrue(any("Commands:" in str(call) for call in mock_print.call_args_list))

    async def test_shell_view_protection(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            workspace = Path(tmpdir)
            shell = InteractiveShell(workspace_root=str(workspace))

            with patch("builtins.print") as mock_print:
                # Test path traversal
                await shell.dispatch_command("view ../outside.txt")
                self.assertTrue(any("Error: Access denied" in str(call) for call in mock_print.call_args_list))

                # Test file not found
                await shell.dispatch_command("view missing.txt")
                self.assertTrue(any("Error: File not found" in str(call) for call in mock_print.call_args_list))

                # Test valid file
                valid_file = workspace / "hello.txt"
                valid_file.write_text("hello world")
                await shell.dispatch_command("view hello.txt")
                self.assertTrue(any("hello world" in str(call) for call in mock_print.call_args_list))

                # Test binary file
                bin_file = workspace / "binary.bin"
                bin_file.write_bytes(b"\x00\x01\x02")
                await shell.dispatch_command("view binary.bin")
                self.assertTrue(any("Error: File appears to be binary" in str(call) for call in mock_print.call_args_list))

    async def test_shell_execute_updates_state(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            shell = InteractiveShell(workspace_root=tmpdir)
            objective = "test objective"
            with patch("src.cognitive.service.MissionExecutorService.execute_payload", new_callable=AsyncMock) as mock_execute:
                mock_result = MagicMock(spec=MissionRunResult)
                mock_result.mission_id = "test-id"
                mock_result.status = "completed"
                mock_result.execution_mode = "local"
                mock_result.verification_summary = "All good"
                mock_result.outputs = {}
                mock_result.memory_updates = []
                mock_result.step_reports = []
                mock_result.artifacts = []
                mock_result.metrics = {}
                mock_result.gaps = []
                mock_result.decision_log = []
                mock_result.started_at = "now"
                mock_result.finished_at = "later"

                mock_execute.return_value = mock_result

                # In real shell, line is added to history before dispatching
                shell.history.append(objective)
                await shell.dispatch_command(objective)

                self.assertIsNotNone(shell.last_mission_id)
                self.assertTrue(shell.last_mission_id.startswith("shell-"))
                self.assertEqual(shell.last_result, mock_result)
                self.assertIn(objective, shell.history)

    async def test_shell_resume(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            shell = InteractiveShell(workspace_root=tmpdir)
            mission_id = "manual-mission-id"
            with patch("src.cognitive.service.MissionExecutorService.reconstruct_run_result") as mock_recon:
                mock_result = MagicMock(spec=MissionRunResult)
                mock_result.mission_id = "manual-mission-id"
                mock_result.status = "completed"
                mock_result.execution_mode = "local"
                mock_result.verification_summary = "Resumed"
                mock_result.outputs = {}
                mock_result.memory_updates = []
                mock_result.step_reports = []
                mock_result.artifacts = []
                mock_result.metrics = {}
                mock_result.gaps = []
                mock_result.decision_log = []
                mock_result.started_at = "now"
                mock_result.finished_at = "later"

                mock_recon.return_value = mock_result

                await shell.dispatch_command(f"resume {mission_id}")

                self.assertEqual(shell.last_mission_id, mission_id)
                self.assertEqual(shell.last_result, mock_result)
                mock_recon.assert_called_once_with(mission_id)

if __name__ == "__main__":
    unittest.main()
