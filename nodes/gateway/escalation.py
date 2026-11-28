"""#15: escalation queue and officer decisions (append-only, one writer per file).

    data/build/escalations.jsonl       written by the gateway: one line per escalated event. While an
                                       escalation is undecided, a new event for the same node, type and
                                       label is appended under the SAME id (an update): latest line wins.
        {"id", "rx_ts", "event": {...full event incl. assess...}, "features": [...] | null}
    data/build/officer_decisions.jsonl written by officer.py: one line per decision
    data/ui/escalation_decisions.jsonl written by UI-1 (same record shape)
        {"id", "decision": confirm|fault|dismiss, "final_label", "overruled", "assess",
         "officer", "note", "ts"}
One writer per file; an escalation decided in either file is decided.

Pending = queued ids with no decision yet. Nothing marked `escalate` may be acted on
until a decision line exists for its id. Decisions on shelter-environment events become
training labels (`training_data()`) for the local model.
"""

from __future__ import annotations

import json
from pathlib import Path

from gateway import REPO, append_line, utc_now

UI_DECISIONS = REPO / "data" / "ui" / "escalation_decisions.jsonl"

DECISIONS = {"confirm": "real_event", "fault": "sensor_fault", "dismiss": "normal"}


def esc_id(event: dict) -> str:
    if "seq" in event:
        return f"{event['node']}-k{event['key_id']}-{event['seq']}"
    return f"{event['node']}-{event['type']}-{event['rx_ts']}"  # gateway-generated (liveness)


def _read(path: Path) -> list[dict]:
    """Every complete line; a line that doesn't parse (e.g. cut off mid-write) is skipped."""
    out = []
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


class EscalationQueue:
    def __init__(self, build_dir: Path, ui_decisions: Path | None = UI_DECISIONS):
        self.queue = build_dir / "escalations.jsonl"
        self.decisions = build_dir / "officer_decisions.jsonl"  # this class (officer.py) writes only here
        self.ui_decisions = ui_decisions  # read-only here: UI-1 owns it

    def add(self, event: dict, features: list | None) -> None:
        append_line(self.queue, {"id": event["esc_id"], "rx_ts": event["rx_ts"], "event": event, "features": features})

    def entries(self) -> dict[str, dict]:
        return {e["id"]: e for e in _read(self.queue)}

    def decided(self) -> dict[str, dict]:
        """Decisions from both files; the first decision recorded for an id wins."""
        out: dict[str, dict] = {}
        for path in (self.decisions, self.ui_decisions):
            if path is None:
                continue
            for d in _read(path):
                if "id" in d and d["id"] not in out and d.get("final_label"):
                    out[d["id"]] = d
        return out

    def pending(self) -> list[dict]:
        done = self.decided()
        return [e for e in self.entries().values() if e["id"] not in done]

    def open_for(self, event: dict) -> str | None:
        """Id of an undecided escalation for the same node, event type and label, if any."""
        a = event.get("assess", {})
        done = self.decided()
        for e in reversed(list(self.entries().values())):
            ev = e["event"]
            if (e["id"] not in done and ev.get("node") == event.get("node") and ev.get("type") == event.get("type")
                    and ev.get("assess", {}).get("label") == a.get("label")):
                return e["id"]
        return None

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
        """(features, label) for decided shelter-environment escalations. A decision covers the whole
        episode, so every reading appended under that id becomes a training row."""
        decided = self.decided()
        X, y = [], []
        for e in _read(self.queue):
            d = decided.get(e.get("id"))
            if d and e.get("features") is not None:
                X.append(e["features"])
                y.append(d["final_label"])
        return X, y
