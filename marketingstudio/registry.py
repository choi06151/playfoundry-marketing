"""Local artifact registry, metric time series and approvals (SQLite).

Core has its own registry; this one makes the studio usable on its own and keeps marketing facts Core has no field for.
Rows are only added. A new file content of the same name is a new version; metrics are never overwritten.
"""
from __future__ import annotations

import contextlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from .common import StudioError, home, now, sha256

SCHEMA = """
CREATE TABLE IF NOT EXISTS artifacts(
  artifact_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, name TEXT NOT NULL, artifact_type TEXT NOT NULL,
  version INTEGER NOT NULL, file_path TEXT NOT NULL, checksum TEXT NOT NULL, source_artifacts TEXT NOT NULL,
  generation TEXT NOT NULL, license TEXT, market TEXT, platform TEXT, language TEXT, content_class TEXT,
  qa_status TEXT NOT NULL, qa_report TEXT, approval_status TEXT NOT NULL, created_at TEXT NOT NULL,
  UNIQUE(project_id, name, artifact_type, version));
CREATE TABLE IF NOT EXISTS metric_observations(
  id INTEGER PRIMARY KEY, project_id TEXT NOT NULL, campaign_id TEXT, asset_name TEXT, variant TEXT, metric TEXT NOT NULL,
  value REAL NOT NULL, denominator REAL, market TEXT, platform TEXT, source TEXT NOT NULL, observed_at TEXT NOT NULL,
  collected_at TEXT NOT NULL, metric_definition TEXT, attribution_window TEXT, confidence TEXT, verification_status TEXT NOT NULL,
  is_sample INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS approvals(
  id INTEGER PRIMARY KEY, project_id TEXT NOT NULL, subject TEXT NOT NULL, action TEXT NOT NULL,
  decision TEXT NOT NULL, decided_by TEXT, note TEXT, created_at TEXT NOT NULL);
"""


@contextlib.contextmanager
def connect():
    home().mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(home() / "studio.db", timeout=30)
    db.row_factory = sqlite3.Row
    try:
        db.executescript(SCHEMA)
        with db:
            yield db
    finally:
        db.close()


def register(project_id: str, path: Path, artifact_type: str, *, name: str | None = None, sources: list[str] | None = None,
             generation: dict | None = None, license: str | None = None, market: str | None = None, platform: str | None = None,
             language: str | None = None, content_class: str | None = None, qa_status: str = "NOT_RUN",
             qa_report: str | None = None) -> dict[str, Any]:
    path = Path(path).resolve()
    if not path.is_file() or not path.stat().st_size:
        raise StudioError("ARTIFACT_FILE_MISSING", f"not a non-empty file: {path}", "artifact")
    name = name or path.stem
    checksum = sha256(path)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        last = db.execute("SELECT * FROM artifacts WHERE project_id=? AND name=? AND artifact_type=? ORDER BY version DESC LIMIT 1",
                          (project_id, name, artifact_type)).fetchone()
        if last and last["checksum"] == checksum and last["file_path"] == str(path):
            # Made again with the same bytes: the file stands, and what it was made from is what was just used.
            db.execute("UPDATE artifacts SET generation=?, source_artifacts=? WHERE artifact_id=?",
                       (json.dumps(generation or {}, ensure_ascii=False), json.dumps(sources or []), last["artifact_id"]))
            if qa_status != "NOT_RUN":
                db.execute("UPDATE artifacts SET qa_status=?, qa_report=? WHERE artifact_id=?", (qa_status, qa_report, last["artifact_id"]))
            return dict(db.execute("SELECT * FROM artifacts WHERE artifact_id=?", (last["artifact_id"],)).fetchone())
        version = (last["version"] if last else 0) + 1
        artifact_id = f"{project_id}:{artifact_type}:{name}:v{version}"
        db.execute("INSERT INTO artifacts VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (artifact_id, project_id, name, artifact_type, version, str(path), checksum, json.dumps(sources or []),
                    json.dumps(generation or {}, ensure_ascii=False), license, market, platform, language, content_class,
                    qa_status, qa_report, "not_requested", now()))
        return dict(db.execute("SELECT * FROM artifacts WHERE artifact_id=?", (artifact_id,)).fetchone())


def latest(project_id: str, artifact_type: str | None = None) -> list[dict[str, Any]]:
    """The newest version of each artifact of a project."""
    with connect() as db:
        rows = db.execute("SELECT * FROM artifacts WHERE project_id=? ORDER BY artifact_type, name, version", (project_id,)).fetchall()
    found = {(r["artifact_type"], r["name"]): dict(r) for r in rows}
    return [r for r in found.values() if artifact_type in (None, r["artifact_type"])]


def set_qa(artifact_id: str, status: str, report: str | None = None) -> None:
    with connect() as db:
        db.execute("UPDATE artifacts SET qa_status=?, qa_report=? WHERE artifact_id=?", (status, report, artifact_id))


def verify(artifact: dict) -> str:
    path = Path(artifact["file_path"])
    if not path.is_file():
        return "missing"
    return "present" if sha256(path) == artifact["checksum"] else "changed"


def record_approval(project_id: str, subject: str, action: str, decision: str, decided_by: str, note: str = "") -> None:
    """Only a person decides. The CLI asks for an interactive confirmation; MCP and Core jobs have no way to call this."""
    if decision not in ("approved", "rejected"):
        raise StudioError("BAD_DECISION", "decision is 'approved' or 'rejected'", "validation")
    with connect() as db:
        db.execute("INSERT INTO approvals(project_id,subject,action,decision,decided_by,note,created_at) VALUES(?,?,?,?,?,?,?)",
                   (project_id, subject, action, decision, decided_by, note, now()))
        db.execute("UPDATE artifacts SET approval_status=? WHERE artifact_id=?", (decision, subject))
