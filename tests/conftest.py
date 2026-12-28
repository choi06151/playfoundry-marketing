import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "modular_laser_idle"


@pytest.fixture(autouse=True)
def studio_home(tmp_path, monkeypatch):
    """Every test writes into its own empty studio home."""
    home = tmp_path / "home"
    monkeypatch.setenv("MARKETINGSTUDIO_HOME", str(home))
    return home


@pytest.fixture
def spec():
    return json.loads((EXAMPLE / "marketing_spec.json").read_text(encoding="utf-8"))


@pytest.fixture
def deck():
    return json.loads((EXAMPLE / "copy.json").read_text(encoding="utf-8"))


@pytest.fixture
def project_folder(tmp_path):
    folder = tmp_path / "project"
    shutil.copytree(EXAMPLE, folder)
    return folder


@pytest.fixture(scope="session")
def fixture_clip():
    return ROOT / "tests" / "fixtures" / "contract" / "fixture_clip.mp4"
