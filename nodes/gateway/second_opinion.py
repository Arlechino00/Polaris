"""#14: a second opinion on escalated node events, logged side by side with the local one.

    VAKYN (decision models, https://vakyn.com/docs/api) when VAKYN_API_KEY is set,
    otherwise, or when VAKYN is unreachable or refuses, a local SVM stand-in.

Only escalated events are asked about: those are what the officer looks at, and it keeps
both the data sent and the latency low. Each answer goes to data/build/second_opinions.jsonl:
    {"id", "rx_ts", "node", "type", "local": {...}, "second": {...}, "agree": bool, "sent_state": {...}|null}

DATA BOUNDARY. VAKYN keeps submitted documents for model improvement unless an owner turns
that off in its console (there is no per-request flag), so what leaves the laptop is
allow-listed: event type, node name, readings and data age. Never locations, road edges,
capacities, occupancy or anything about medical points. `sent_state` records exactly
what was sent, for audit. VAKYN is tested on English only, so states are JSON with
English keys and the questions are English.

The SVM stand-in is a different model family from the local random forest (RBF kernel,
Platt-calibrated probabilities), but it learns from the same SYNTHETIC data, so its
errors are partly correlated with the local model's. It has no severity labels to learn
from, so its severity is the shared rule (severity_source: "rule"). VAKYN is the
genuinely independent opinion.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sklearn.calibration import CalibratedClassifierCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from assess import Assessor, signals, synth
from gateway import append_line

# What may leave the laptop. Anything not listed is dropped.
ALLOWED_FIELDS = {
    "type", "node", "rx_ts", "co_ppm", "co2_ppm", "gas", "gas_rel", "gas_alarm", "smoke", "pm25", "temp_c", "rh",
    "water", "door", "power", "presence", "cn0_drop_db", "agc_drop", "silent_s", "uptime_s", "sensor_ok",
}
NEVER_SEND_TYPES = {"shelter_status", "medpoint_status"}  # capacity and medical-point facts stay local

QUESTIONS = {
    "event": {
        "type": "choice",
        "instructions": "One reading from a sensor node inside a civil-defence shelter, or on a route to it.",
        "criteria": {
            "real_event": "A real hazard: gas, carbon monoxide, smoke, a blocked road, interference.",
            "sensor_fault": "A sensor artefact or malfunction, not a real hazard.",
            "normal": "Nothing is happening.",
        },
    },
    "severity": {
        "type": "score",
        "criteria": ["no hazard", "minor, keep watching", "moderate, act soon",
                     "serious, act now", "life-threatening now"],
    },
    "needs_human": {
        "type": "noul",
        "criteria": {"true": "A civil-protection officer should decide before anything is done.",
                     "false": "No officer decision needed; log only."},
    },
}


def build_state(event: dict) -> dict | None:
    """The allow-listed view of an event, or None if this event type must never be sent."""
    if event.get("type") in NEVER_SEND_TYPES:
        return None
    return {k: v for k, v in event.items() if k in ALLOWED_FIELDS}


class VakynError(Exception):
    pass


class VakynClient:
    def __init__(self, api_key: str, base_url: str = "https://api.vakyn.com", model: str = "vakyn-max",
                 timeout: float = 10.0):
        self.api_key, self.base_url, self.model, self.timeout = api_key, base_url.rstrip("/"), model, timeout

    @classmethod
    def from_env(cls) -> "VakynClient | None":
        key = os.environ.get("VAKYN_API_KEY")
        if not key:
            return None
        return cls(key, os.environ.get("VAKYN_BASE_URL", "https://api.vakyn.com"))

    def ask(self, state: dict) -> dict:
        body = json.dumps({"model": self.model, "state": state, "questions": QUESTIONS}).encode()
        req = urllib.request.Request(f"{self.base_url}/v1/systemone", data=body, method="POST", headers={
            "Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data, rid = json.loads(r.read()), r.headers.get("x-vakyn-request-id")
        except urllib.error.HTTPError as e:  # 401 bad key, 402 no balance, 429, 5xx
            raise VakynError(f"vakyn HTTP {e.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise VakynError(f"vakyn unreachable ({e.__class__.__name__})") from None
        a = data["answers"]
        level = a["severity"]["score"]  # expected level index, 0 = "no hazard"
        return {"source": "vakyn", "model": data.get("model"), "request_id": rid, "independent": True,
                "label": a["event"]["choice"], "conf": a["event"]["confidence"],
                "severity": max(1, min(5, round(level) + 1)), "severity_source": "vakyn",
                "needs_human": a["needs_human"]["noul"] >= 0.5}


class SvmStandIn:
    """RBF SVM with Platt-calibrated probabilities on the same features as the local model."""

    def __init__(self, model, version: str):
        self.model, self.version = model, version

    @classmethod
    def trained(cls, seed: int = 7, n: int = 4000, extra: tuple[list, list] | None = None) -> "SvmStandIn":
        X, y = synth(n, seed)
        if extra and extra[0]:
            X, y = X + list(extra[0]) * 5, y + list(extra[1]) * 5  # SVC has no simple per-row weight here
        # Isotonic calibration with cv=3 avoids Platt/sigmoid matmul overflow on near-separable data.
        svm = CalibratedClassifierCV(SVC(kernel="rbf", C=10, gamma="scale", random_state=seed),
                                     method="isotonic", cv=3, ensemble=False)
        model = make_pipeline(StandardScaler(), svm).fit(X, y)
        k = len(extra[0]) if extra else 0
        return cls(model, f"svm-rbf-s{seed}-n{n}" + (f"+officer-{k}" if k else ""))

    def ask(self, feats: list) -> dict:
        probs = dict(zip(self.model.classes_, self.model.predict_proba([feats])[0]))
        label = str(max(probs, key=probs.get))
        return {"label": label, "conf": round(float(probs[label]), 2)}


class SecondOpinion:
    def __init__(self, build_dir: Path, vakyn: VakynClient | None, standin: SvmStandIn, background: bool = True):
        self.log = build_dir / "second_opinions.jsonl"
        self.vakyn, self.standin = vakyn, standin
        self.pool = ThreadPoolExecutor(max_workers=2) if background else None

    def submit(self, event: dict, feats: list | None) -> None:
        """Called by the gateway for escalated events; never blocks frame handling."""
        if self.pool:
            self.pool.submit(self.ask, event, feats)
        else:
            self.ask(event, feats)

    def ask(self, event: dict, feats: list | None) -> dict:
        local = event.get("assess", {})
        state, second, sent = build_state(event), None, None
        vakyn_ok, vakyn_error = None, None
        reason = "no VAKYN_API_KEY" if self.vakyn is None else None
        if state is None:
            reason = f"{event.get('type')} is never sent (capacity or medical point)"
        elif self.vakyn is not None:
            sent = state  # record before the call: a timeout or 5xx can happen after bytes leave the laptop
            try:
                second = self.vakyn.ask(state)
                vakyn_ok = True
            except VakynError as e:
                vakyn_ok = False
                vakyn_error = str(e)
                reason = vakyn_error
        if second is None:
            second = self._standin(event, feats)
            second["fallback_reason"] = reason
        rec = {"id": event.get("esc_id"), "rx_ts": event.get("rx_ts"), "node": event.get("node"),
               "type": event.get("type"),
               "local": {k: local.get(k) for k in ("label", "severity", "conf", "escalate", "model")},
               "second": second, "agree": second["label"] == local.get("label") if second["independent"] else None,
               "sent_state": sent}
        if vakyn_ok is not None:
            rec["vakyn_ok"] = vakyn_ok
            if vakyn_error is not None:
                rec["vakyn_error"] = vakyn_error
        append_line(self.log, rec)
        return rec

    def _standin(self, event: dict, feats: list | None) -> dict:
        if event.get("type") != "shelter_env" or feats is None:
            # No model can judge this event type offline: echo the local rule, and say it isn't independent.
            return {"source": "standin-rules", "model": "none", "independent": False,
                    "label": event.get("assess", {}).get("label"), "conf": None,
                    "severity": event.get("assess", {}).get("severity"), "severity_source": "rule", "needs_human": True}
        p = self.standin.ask(feats)
        sig = signals(event.get("co_ppm"), event.get("gas"), event.get("gas_alarm"), event.get("pm25"))
        sev = Assessor._severity(event, sig) if p["label"] == "real_event" else (2 if p["label"] == "sensor_fault" else 1)
        return {"source": "standin-svm", "model": self.standin.version, "independent": False,
                "label": p["label"], "conf": p["conf"],
                "severity": sev, "severity_source": "rule",
                "needs_human": p["conf"] < Assessor.ESCALATE_BELOW or sev >= 4}
