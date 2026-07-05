from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.cognitive.service import MissionExecutorService


class MissionServiceExtensionTests(unittest.IsolatedAsyncioTestCase):
    async def test_list_and_load_missions(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            service = MissionExecutorService(workspace_root=tmpdir)
            payload = {
                "workspace_id": "workspace-test",
                "title": "Test Mission",
                "objective": "Test mission discovery.",
                "steps": [],
            }

            # 1. Execute a mission to create a record
            result = await service.execute_payload(payload)
            mission_id = result.mission_id

            # 2. Test list_missions
            missions = service.list_missions()
            self.assertEqual(len(missions), 1)
            self.assertEqual(missions[0]["id"], mission_id)
            self.assertEqual(missions[0]["title"], "Test Mission")

            # 3. Test load_mission_result
            loaded_result = service.load_mission_result(mission_id)
            self.assertEqual(loaded_result.mission_id, mission_id)
            self.assertEqual(loaded_result.status, "completed")

            # 4. Test load_mission_payload
            loaded_payload = service.load_mission_payload(mission_id)
            self.assertEqual(loaded_payload["id"], mission_id)
            self.assertEqual(loaded_payload["title"], "Test Mission")

    async def test_load_non_existent_mission_raises_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            service = MissionExecutorService(workspace_root=tmpdir)
            with self.assertRaises(FileNotFoundError):
                service.load_mission_result("non-existent-id")


if __name__ == "__main__":
    unittest.main()
