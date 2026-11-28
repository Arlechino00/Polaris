"""Finds which node sent a version-2 frame (NODES-2), from its 6-byte rolling pseudonym.

For every key the gateway holds, it precomputes the pseudonyms of the seqs it expects next:
from the oldest seq the replay window still accepts up to LOOKAHEAD past the newest. A node
that rebooted skips ahead by up to its NVS reservation (SEQ_RESERVE = 256 in the firmware),
which LOOKAHEAD covers. A pseudonym not in the table triggers a deeper search, at most once per
SCAN_EVERY_S, so random frames cannot make the gateway burn CPU.

A match is only a candidate: the frame is accepted only if ChaCha20-Poly1305 opens it with that
node's key and seq, and the replay guard has not seen that seq.
"""

from __future__ import annotations

import time

from frame import PID_LEN, pid_key, pseudonym
from replay import WINDOW

LOOKAHEAD = 512
SCAN = 1 << 16
SCAN_EVERY_S = 5.0


class Pseudonyms:
    def __init__(self, keys: dict[tuple[int, int], bytes], replay, clock=time.monotonic):
        """keys: (node_id, key_id) -> 32-byte key. replay: replay.ReplayGuard (for each key's newest seq)."""
        self.replay = replay
        self.clock = clock
        self.pkeys = {nk: pid_key(k) for nk, k in keys.items()}
        self.table: dict[bytes, list[tuple[int, int, int]]] = {}
        self.ranges: dict[tuple[int, int], range] = {}
        self.last_scan = float("-inf")
        for nk in self.pkeys:
            self._fill(nk)

    def _newest(self, nk: tuple[int, int]) -> int | None:
        cur = self.replay.state.get(f"{nk[0]}:{nk[1]}")
        return cur["max"] if cur else None

    def _fill(self, nk: tuple[int, int], newest: int | None = None) -> None:
        newest = self._newest(nk) if newest is None else newest
        lo = 0 if newest is None else max(0, newest - WINDOW + 1)
        hi = (0 if newest is None else newest + 1) + LOOKAHEAD
        old = self.ranges.get(nk, range(0))
        for seq in old:  # drop this key's previous entries
            pid = pseudonym(self.pkeys[nk], seq)
            rest = [c for c in self.table.get(pid, []) if (c[0], c[1]) != nk]
            if rest:
                self.table[pid] = rest
            else:
                self.table.pop(pid, None)
        for seq in range(lo, hi):
            self.table.setdefault(pseudonym(self.pkeys[nk], seq), []).append((nk[0], nk[1], seq))
        self.ranges[nk] = range(lo, hi)

    def lookup(self, pid: bytes) -> list[tuple[int, int, int]]:
        """Candidates (node_id, key_id, seq) for a pseudonym; may be empty."""
        if len(pid) != PID_LEN:
            return []
        hit = self.table.get(pid)
        if hit:
            return list(hit)
        if self.clock() - self.last_scan < SCAN_EVERY_S:
            return []
        self.last_scan = self.clock()
        found = []
        for nk, pk in self.pkeys.items():
            start = self.ranges[nk].stop
            for seq in range(start, start + SCAN):
                if pseudonym(pk, seq) == pid:
                    found.append((nk[0], nk[1], seq))
                    break
        return found

    def accepted(self, node_id: int, key_id: int, seq: int) -> None:
        """After the replay guard accepted seq: slide this key's table forward."""
        nk = (node_id, key_id)
        if nk in self.pkeys and (seq >= self.ranges[nk].stop - LOOKAHEAD // 2 or seq < self.ranges[nk].start):
            self._fill(nk)
