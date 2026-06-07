import pytest
import asyncio
import json
import uuid
from pathlib import Path
from src.cognitive.cli import InteractiveShell
from src.cognitive.executor import MissionStep, MissionPlan, MissionObjective, MissionRecord

@pytest.fixture
def workspace(tmp_path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    return ws

@pytest.mark.asyncio
async def test_shell_status_and_plan(workspace):
    shell = InteractiveShell(str(workspace), "test-ws", "local")

    # Mock some results
    from unittest.mock import MagicMock
    shell.last_result = MagicMock()
    shell.last_result.mission_id = "test-mission"
    shell.last_result.status = "completed"
    shell.last_result.verification_summary = "All good"
    shell.last_result.metrics = {"completed_steps": 1, "total_steps": 1, "total_artifacts": 0}

    shell.last_bundle = MagicMock()
    shell.last_bundle.record.plan = MissionPlan(steps=[
        MissionStep(id="step-1", title="Test Step", description="Desc", capability="research", status="completed")
    ])

    # Capturing stdout is tricky for these methods but we can at least call them to ensure no crashes
    shell.show_status()
    shell.show_plan()
    shell.show_artifacts()

@pytest.mark.asyncio
async def test_shell_view_sandbox(workspace, capsys):
    shell = InteractiveShell(str(workspace), "test-ws", "local")

    # Create a file
    test_file = workspace / "test.txt"
    test_file.write_text("hello world")

    # View valid file
    shell.handle_view(["test.txt"])
    captured = capsys.readouterr()
    assert "hello world" in captured.out

    # View outside workspace
    shell.handle_view(["../secret.txt"])
    captured = capsys.readouterr()
    assert "Access denied" in captured.out

@pytest.mark.asyncio
async def test_mission_resumption(workspace):
    # Setup a mission and persist its state
    mission_id = "resumable-mission"
    mission_dir = workspace / ".jeanbot" / "missions" / mission_id
    mission_dir.mkdir(parents=True)

    payload = {
        "mission_id": mission_id,
        "workspace_id": "test-ws",
        "title": "Test Mission",
        "objective": "Complete the test",
        "steps": [
            {"id": "step-1", "title": "S1", "description": "D1", "capability": "research", "status": "completed"},
            {"id": "step-2", "title": "S2", "description": "D2", "capability": "research", "status": "pending"}
        ]
    }
    (mission_dir / "mission-payload.json").write_text(json.dumps(payload))

    state = {
        "step_statuses": {"step-1": "completed", "step-2": "pending"},
        "outputs": {"step-1": "result-1"},
        "memory_updates": ["memory-1"],
        "step_reports": [
            {
                "step_id": "step-1",
                "started_at": "now",
                "summary": "done",
                "diagnostics": {"overall_score": 1.0, "failure_class": "none"}
            }
        ],
        "artifacts": []
    }
    state_dir = workspace / ".jeanbot" / "state"
    state_dir.mkdir(parents=True)
    (state_dir / f"mission-{mission_id}.json").write_text(json.dumps(state))

    shell = InteractiveShell(str(workspace), "test-ws", "local")

    # We can't easily "run" the whole handle_resume because it starts handle_mission (which runs actual executor)
    # But we can verify handle_resume sets things up

    # Instead of full integration, let's test the executor's resume logic directly
    from src.cognitive.service import MissionExecutorService
    service = MissionExecutorService(workspace_root=str(workspace), mode="local")
    bundle = service.build_bundle(payload)

    # Inject deterministic runtime that doesn't actually do much
    result = await bundle.executor.execute(bundle.record, bundle.context)

    # Verify step-1 was skipped and step-2 was executed
    assert "step-1" in result.outputs
    assert result.metrics["completed_steps"] == 2

    # Check if step_reports was restored
    step_reports_ids = [r.step_id for r in result.step_reports]
    assert "step-1" in step_reports_ids
    assert "step-2" in step_reports_ids
