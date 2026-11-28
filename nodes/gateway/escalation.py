"""#15: escalation queue and officer decisions (append-only, one writer per file).

    data/build/escalations.jsonl       written by the gateway: one line per escalated event
        {"id", "rx_ts", "event": {...full event incl. assess...}, "features": [...] | null}
    data/build/officer_decisions.jsonl written by the officer tool or the UI: one line per decision
        {"id", "decision": confirm|fault|dismiss, "final_label", "overruled", "assess",
         "officer", "note", "ts"}

Pending = queued ids with no decision yet. Nothing marked `escalate` may be acted on
until a decision line exists for its id. Decisions on shelter-environment events become
training labels (`training_data()`) for the local model.
"""

from __future__ import annotations

import json
from pathlib import Path

from gateway import append_line, utc_now

DECISIONS = {"confirm": "real_event", "fault": "sensor_fault", "dismiss": "normal"}


def esc_id(event: dict) -> str:
    if "seq" in event:
        return f"{event['node']}-k{event['key_id']}-{event['seq']}"
    return f"{event['node']}-{event['type']}-{event['rx_ts']}"  # gateway-generated (liveness)


def _read(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []


class EscalationQueue:
    def __init__(self, build_dir: Path):
        self.queue = build_dir / "escalations.jsonl"
        self.decisions = build_dir / "officer_decisions.jsonl"

    def add(self, event: dict, features: list | None) -> None:
        append_line(self.queue, {"id": event["esc_id"], "rx_ts": event["rx_ts"], "event": event, "features": features})

    def entries(self) -> dict[str, dict]:
        return {e["id"]: e for e in _read(self.queue)}

    def decided(self) -> dict[str, dict]:
        return {d["id"]: d for d in _read(self.decisions)}

    def pending(self) -> list[dict]:
        done = self.decided()
        return [e for e in self.entries().values() if e["id"] not in done]

    def decide(self, id_: str, decision: str, officer: str, note: str = "") -> dict:
        if decision not in DECISIONS:
            raise ValueError(f"decision must be one of {sorted(DECISIONS)}")
        entry = self.entries().get(id_)
        if entry is None:
            raise KeyError(f"no escalation {id_!r}")
        if id_ in self.decided():
            raise ValueError(f"{id_} already decided")
        assess = entry["event"].get("assess", {})
        final = DECISIONS[decision]
        rec = {"id": id_, "decision": decision, "final_label": final, "overruled": assess.get("label") != final,
               "assess": assess, "officer": officer, "note": note, "ts": utc_now()}
        append_line(self.decisions, rec)
        return rec

    def training_data(self) -> tuple[list, list]:
        """(features, label) for decided shelter-environment escalations."""
        entries = self.entries()
        X, y = [], []
        for d in self.decided().values():
            e = entries.get(d["id"])
            if e and e.get("features") is not None:
                X.append(e["features"])
                y.append(d["final_label"])
        return X, y
