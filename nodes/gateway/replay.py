"""Per-node replay protection that survives a gateway restart.

A 64-frame sliding window per (node_id, key_id): a seq is accepted once,
and anything older than the window is refused. State is written atomically
after every accepted frame. If the state file is lost, the window is rebuilt
from the event log by treating everything up to the highest seen seq as used,
which errs on the side of rejecting.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

WINDOW = 64


class ReplayGuard:
    def __init__(self, state_path: Path):
        self.state_path = state_path
        self.state: dict[str, dict] = {}
        if state_path.exists():
            self.state = json.loads(state_path.read_text())

    @staticmethod
    def _key(node_id: int, key_id: int) -> str:
        return f"{node_id}:{key_id}"

    def rebuild_from_log(self, events_path: Path) -> None:
        """Only used when no state file exists."""
        if self.state or not events_path.exists():
            return
        for line in events_path.read_text().splitlines():
            try:
                ev = json.loads(line)
                k = self._key(ev["node_id"], ev["key_id"])
                seq = int(ev["seq"])
            except (ValueError, KeyError, TypeError):
                continue
            cur = self.state.get(k)
            if cur is None or seq > cur["max"]:
                self.state[k] = {"max": seq, "mask": (1 << WINDOW) - 1}
        self._save()

    def check(self, node_id: int, key_id: int, seq: int) -> str | None:
        """Return a reject reason, or None if this seq is fresh. Does not record it."""
        cur = self.state.get(self._key(node_id, key_id))
        if cur is None or seq > cur["max"]:
            return None
        age = cur["max"] - seq
        if age >= WINDOW:
            return "replay_too_old"
        if cur["mask"] >> age & 1:
            return "replay"
        return None

    def accept(self, node_id: int, key_id: int, seq: int) -> None:
        k = self._key(node_id, key_id)
        cur = self.state.get(k)
        if cur is None:
            cur = {"max": seq, "mask": 1}
        elif seq > cur["max"]:
            shift = seq - cur["max"]
            mask = (cur["mask"] << shift) | 1 if shift < WINDOW else 1
            cur = {"max": seq, "mask": mask & ((1 << WINDOW) - 1)}
        else:
            cur = {"max": cur["max"], "mask": cur["mask"] | (1 << (cur["max"] - seq))}
        self.state[k] = cur
        self._save()

    def _save(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        with open(tmp, "w") as f:
            json.dump(self.state, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.state_path)
