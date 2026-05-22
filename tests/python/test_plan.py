from __future__ import annotations

import unittest
from src.cognitive.service import MissionExecutorService

class PlanMissionTests(unittest.IsolatedAsyncioTestCase):
    def test_plan_mission_returns_decomposition(self):
        service = MissionExecutorService(workspace_root="/tmp")
        payload = {
            "workspace_id": "workspace-1",
            "title": "Test Mission",
            "objective": "Plan this mission.",
            "steps": [
                {
                    "id": "step-1",
                    "title": "Analyze",
                    "description": "Analyze context",
                    "capability": "research",
                }
            ]
        }

        plan_result = service.plan_mission(payload)

        self.assertEqual(plan_result["title"], "Test Mission")
        self.assertEqual(len(plan_result["steps"]), 1)
        self.assertEqual(plan_result["steps"][0]["id"], "step-1")
        self.assertIn("Plan for Test Mission", plan_result["summary"])

if __name__ == "__main__":
    unittest.main()
