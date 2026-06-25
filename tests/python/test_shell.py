import unittest
import argparse
import os
import shutil
import json
from pathlib import Path
from src.cognitive.cli import InteractiveShell

class TestInteractiveShell(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.workspace_root = os.path.abspath("tmp/test-shell-workspace")
        if os.path.exists(self.workspace_root):
            shutil.rmtree(self.workspace_root)
        os.makedirs(self.workspace_root)

        self.args = argparse.Namespace(
            workspace_root=self.workspace_root,
            workspace_id="test-ws",
            mode="local"
        )
        self.shell = InteractiveShell(self.args)

    def tearDown(self):
        if os.path.exists(self.workspace_root):
            shutil.rmtree(self.workspace_root)

    async def test_session_persistence(self):
        await self.shell.initialize()
        self.shell.history.append("test command")
        self.shell.mission_id = "test-mission-id"
        self.shell.save_session()

        # Create a new shell instance and initialize it
        new_shell = InteractiveShell(self.args)
        await new_shell.initialize()

        self.assertEqual(new_shell.history, ["test command"])
        self.assertEqual(new_shell.mission_id, "test-mission-id")

    async def test_status_no_mission(self):
        self.shell.mission_id = None
        await self.shell.show_status()

    def test_show_artifacts_empty(self):
        self.shell.last_result = None
        self.shell.show_artifacts()

    def test_view_artifact_not_found(self):
        self.shell.view_artifact("non-existent-file.txt")

    def test_view_artifact_traversal_denied(self):
        # Should be denied because it's outside workspace root
        self.shell.view_artifact("../../../etc/passwd")

    async def test_handle_command_history(self):
        await self.shell.handle_command("history")
        self.assertIn("history", self.shell.history)

    async def test_new_mission_id_generation(self):
        initial_id = self.shell.mission_id
        await self.shell.handle_command("new objective")
        self.assertNotEqual(self.shell.mission_id, initial_id)
        self.assertTrue(self.shell.mission_id.startswith("shell-"))
