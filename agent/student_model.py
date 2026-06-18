"""The student model — compact, persistent memory of ONE learner.

This is the agent's long-term memory. It is NOT the chat transcript: it is the
distilled state that matters across sessions — which concepts a student has
mastered and, crucially, which *root misconceptions* they hold and whether
those are still open. A new session reloads this in a few hundred tokens
instead of replaying weeks of conversation.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

_STORE = Path(__file__).with_name("student_models")


def _path(student_id: str) -> Path:
    _STORE.mkdir(exist_ok=True)
    return _STORE / f"{student_id}.json"


def load(student_id: str) -> dict:
    p = _path(student_id)
    if p.exists():
        return json.loads(p.read_text())
    return {
        "student_id": student_id,
        "mastered": [],         # concepts demonstrably understood
        "misconceptions": [],   # {concept, misconception, evidence, status, since}
    }


def save(model: dict) -> None:
    _path(model["student_id"]).write_text(json.dumps(model, indent=2))


def log_misconception(model: dict, concept: str, misconception: str, evidence: str) -> dict:
    """Record (or refresh) a diagnosed root misconception as OPEN."""
    for m in model["misconceptions"]:
        if m["concept"] == concept and m["status"] == "open":
            m["evidence"] = evidence  # already tracking it; update the evidence
            return model
    model["misconceptions"].append({
        "concept": concept,
        "misconception": misconception,
        "evidence": evidence,
        "status": "open",
        "since": date.today().isoformat(),
    })
    return model


def mark_mastered(model: dict, concept: str, evidence: str) -> dict:
    """Close any open misconception on this concept and record mastery."""
    for m in model["misconceptions"]:
        if m["concept"] == concept and m["status"] == "open":
            m["status"] = "resolved"
            m["resolved_evidence"] = evidence
    if concept not in model["mastered"]:
        model["mastered"].append(concept)
    return model


def open_misconceptions(model: dict) -> list[dict]:
    return [m for m in model["misconceptions"] if m["status"] == "open"]
