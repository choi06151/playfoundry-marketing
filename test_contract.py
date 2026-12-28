"""Contract test: proves that this studio works through Core. Copy it unchanged; describe your studio in contract_cases.json.

Run it with Core's Python:   <core>/.venv/Scripts/python.exe -m pytest -p no:cacheprovider test_contract.py
It uses a temporary Core home. Your real workspace, jobs and studios are not touched.

STUDIO_ROOT      folder of the studio, default: the folder of this file
STUDIO_OPTIONS   JSON, the same as 'options' in config/studios.yaml, for paths that differ between machines
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

import pytest

from gamestudio.config import load_settings
from gamestudio.core.app import Core
from gamestudio.core.domain.contracts import ArtifactRegistration, JobRequest, ProjectCreate
from gamestudio.core.registry.service import RUNNABLE, load_manifest
from gamestudio.errors import CATEGORIES, CoreError
from gamestudio.workers.worker import Worker

ROOT = Path(os.environ.get("STUDIO_ROOT") or Path(__file__).parent).resolve()
MANIFEST = ROOT / "STUDIO_MANIFEST.json"
SPEC = json.loads((ROOT / "contract_cases.json").read_text(encoding="utf-8"))
CASES, REFUSED = SPEC["cases"], SPEC.get("refused_inputs", [])


@pytest.fixture(scope="module")
def studio(tmp_path_factory):
    home = tmp_path_factory.mktemp("core")
    core = Core(load_settings(home, workspace=str(home / "ws"), logs=str(home / "logs"), poll_seconds=0.02, retry_backoff_seconds=0.01, min_free_disk_mb=1))
    core.registry.register(manifest_path=str(MANIFEST), configuration=json.loads(os.environ.get("STUDIO_OPTIONS", "{}")))
    core.project_id = core.projects.create(ProjectCreate(name="Contract Test"))["project_id"]
    yield core
    core.close()


def run(core: Core, case: dict) -> dict:
    refs = []
    for a in case.get("artifacts", []):
        row = core.artifacts.register(ArtifactRegistration(project_id=core.project_id, name=Path(a["file"]).stem, artifact_type=a["artifact_type"], file_path=str(ROOT / a["file"])))
        refs.append({"artifact_id": row["artifact_id"], "role": a["role"]})
    job = core.jobs.submit(JobRequest(project_id=core.project_id, studio_id=load_manifest(MANIFEST).studio_id, capability_id=case["capability_id"], input=case["input"], input_artifacts=refs))
    if job["status"] == "WaitingForApproval":
        pytest.skip(f"needs the user's approval, so this test does not run it: {job['status_reason']}")
    worker = Worker(core, capacity=1)
    thread = threading.Thread(target=worker.run, kwargs={"until_idle": True}, daemon=True)
    thread.start()
    thread.join(job["timeout_seconds"] + 60)
    worker.stop()
    return core.jobs.result(job["job_id"])


def test_manifest():
    manifest = load_manifest(MANIFEST)
    runnable = {c.id for c in manifest.capabilities if c.implementation_status in RUNNABLE}
    assert runnable, "a studio needs at least one capability that works"
    assert not [c.id for c in manifest.capabilities if c.id not in runnable and not c.status_reason], "a capability that cannot run needs a status_reason"
    proven = {c["capability_id"] for c in CASES if "error_code" not in c.get("expect", {})}
    assert runnable <= proven, f"contract_cases.json has no successful case for: {sorted(runnable - proven)}"


def test_health(studio):
    report = studio.registry.health(load_manifest(MANIFEST).studio_id)
    assert report["status"] == "Available", report


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_case(studio, case):
    expect, result = case.get("expect", {}), run(studio, case)
    capability = next(c for c in load_manifest(MANIFEST).capabilities if c.id == case["capability_id"])
    if "error_code" in expect:
        assert result["status"] in {"Failed", "TimedOut"} and result["error"]["code"] == expect["error_code"], result
        assert result["error"]["category"] == expect.get("error_category", result["error"]["category"]) and result["error"]["category"] in CATEGORIES
        return
    assert result["status"] == expect.get("status", "Completed"), result["error"] or result["status_reason"]
    assert expect.get("output", {}).items() <= result["output"].items(), result["output"]
    types = [a["artifact_type"] for a in result["artifacts"]]
    assert set(expect.get("artifact_types", types)) <= set(types) and set(types) <= set(capability.produces), f"made {types}, the manifest says {capability.produces}"
    for a in result["artifacts"]:
        assert a["file_path"] is None or studio.artifacts.verify(a["artifact_id"])["file_status"] == "present"
    if result["status"] == "Completed":
        row = next(c for c in studio.registry.get(load_manifest(MANIFEST).studio_id)["capabilities"] if c["capability_id"] == capability.id)
        assert row["verification"] == "verified"
    if capability.deterministic:
        again = run(studio, case)
        assert [a["checksum"] for a in again["artifacts"]] == [a["checksum"] for a in result["artifacts"]] and again["output"] == result["output"], "the manifest says deterministic"


@pytest.mark.parametrize("case", REFUSED, ids=[c["name"] for c in REFUSED])
def test_wrong_input_is_refused(studio, case):
    with pytest.raises(CoreError) as e:
        run(studio, case)
    assert e.value.category == "validation"
