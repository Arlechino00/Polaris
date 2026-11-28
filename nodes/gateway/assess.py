"""#13: local assessment of each verified node event (IFACE-2 `assess` object).

    assess = {"label": normal|real_event|sensor_fault|unknown, "severity": 1-5,
              "conf": 0-1, "escalate": bool, "source": "local", "model": str,
              "reasons": [str, ...]}

Shelter environment frames go through a small random forest trained on SYNTHETIC
events (SCENARIO: no real incident data exists), followed by explicit guard rules
that the model can never override:
  - a lone MQ-5 rise is a suspected sensor fault until a second signal agrees (GO-1);
  - the certified detector's contact is a real event on its own;
  - physically impossible CO jumps without corroboration are sensor faults;
  - a plausible electrochemical CO reading above the warning level is real on its own.
Route reports, liveness and status events use plain rules. Severity is a rule on the
readings, never learned. `escalate` means the officer decides: nothing high-risk is
acted on automatically. Thresholds are placeholders, not medical guidance.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime

from sklearn.ensemble import RandomForestClassifier

LABELS = ["normal", "real_event", "sensor_fault"]
FEATURES = ["co", "co_rate", "gas", "gas_rel", "gas_rel_rate", "gas_alarm", "pm25", "pm_rate", "temp", "rh", "n_signals"]

CO_WARN, CO_HIGH, CO_DANGER = 30, 50, 100  # ppm, PLACEHOLDER
PM_SMOKE, PM_HEAVY = 150, 250              # ug/m3, PLACEHOLDER
CO_MAX_RATE = 150                          # ppm/min no real room fills that fast without other signs


def _ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def signals(co, gas, gas_alarm, pm25) -> list[str]:
    """Independent hazard signals present in one frame."""
    out = []
    if co is not None and co >= CO_WARN:
        out.append("CO")
    if gas:
        out.append("MQ-5")
    if gas_alarm:
        out.append("certified detector")
    if pm25 is not None and pm25 >= PM_SMOKE:
        out.append("smoke (PM2.5)")
    return out


def features(ev: dict, prev: dict | None) -> list[float]:
    co, pm = ev.get("co_ppm"), ev.get("pm25")
    dt_min = max((_ts(ev["rx_ts"]) - _ts(prev["rx_ts"])) / 60, 1 / 60) if prev else None

    def rate(key):
        if dt_min is None or ev.get(key) is None or prev.get(key) is None:
            return 0.0
        return (ev[key] - prev[key]) / dt_min

    def tri(v):  # missing = not sensed = -1, never false
        return -1.0 if v is None else float(bool(v))

    return [
        -1.0 if co is None else float(co), rate("co_ppm"),
        tri(ev.get("gas")), float(ev.get("gas_rel", 0)), rate("gas_rel"),
        tri(ev.get("gas_alarm")),
        -1.0 if pm is None else float(pm), rate("pm25"),
        float(ev.get("temp_c", 15.0)),
        float(ev.get("rh", 50)),
        float(len(signals(co, ev.get("gas"), ev.get("gas_alarm"), pm))),
    ]


# ---------------------------------------------------------------- synthetic training data

def synth(n: int, seed: int) -> tuple[list[list[float]], list[str]]:
    """SCENARIO events. Feature vectors are built directly (rates included)."""
    r = random.Random(seed)
    X, y = [], []

    def row(co, co_rate, gas, gas_rel, gas_rel_rate, alarm, pm, pm_rate, temp, rh=None):
        rh = r.uniform(30, 80) if rh is None else rh
        sig = signals(co if co >= 0 else None, gas == 1, alarm == 1, pm if pm >= 0 else None)
        return [co, co_rate, gas, gas_rel, gas_rel_rate, alarm, pm, pm_rate, temp, rh, len(sig)]

    for _ in range(n):
        kind = r.choice(["normal"] * 4 + ["co", "leak", "smoke", "fault_mq", "fault_co", "fault_pm"])
        if kind == "normal":
            x = row(r.uniform(0, 9), r.uniform(-2, 2), 0, r.uniform(0, 25), r.uniform(-5, 5), 0,
                    r.uniform(3, 80), r.uniform(-10, 10), r.uniform(4, 28))
            label = "normal"
        elif kind == "co":  # generator exhaust: steady climb
            x = row(r.uniform(30, 300), r.uniform(1, 40), r.choice([0, 0, 1]), r.uniform(0, 60), r.uniform(-5, 20), 0,
                    r.uniform(5, 120), r.uniform(-5, 15), r.uniform(5, 30))
            label = "real_event"
        elif kind == "leak":  # combustible gas: MQ-5 plus a second signal
            co = r.choice([r.uniform(0, 20), r.uniform(30, 200)])
            alarm = 1 if co < 30 else r.choice([0, 1])
            x = row(co, r.uniform(0, 20), 1, r.uniform(50, 255), r.uniform(2, 60), alarm,
                    r.uniform(5, 100), r.uniform(-5, 10), r.uniform(5, 28))
            label = "real_event"
        elif kind == "smoke":
            if r.random() < 0.5:  # fire inside or close by: CO climbing with the smoke
                x = row(r.uniform(15, 400), r.uniform(2, 60), r.choice([0, 1]), r.uniform(10, 150), r.uniform(0, 40),
                        0, r.uniform(150, 900), r.uniform(20, 300), r.uniform(15, 45), r.uniform(15, 70))
            else:  # smoke drifting in from outside: little CO, CO and PM can sit steady
                x = row(r.uniform(0, 15), r.uniform(-2, 3), 0, r.uniform(0, 40), r.uniform(-5, 10), 0,
                        r.uniform(150, 900), r.uniform(-20, 300), r.uniform(5, 35), r.uniform(15, 100))
            label = "real_event"
        elif kind == "fault_mq":  # lone MQ-5 jump: drift, humidity, heater glitch
            x = row(r.uniform(0, 15), r.uniform(-2, 2), 1, r.uniform(50, 255), r.uniform(20, 400), 0,
                    r.uniform(3, 80), r.uniform(-10, 10), r.uniform(4, 28))
            label = "sensor_fault"
        elif kind == "fault_co":  # electrochemical cell glitch: impossible step
            x = row(r.uniform(300, 2000), r.uniform(300, 5000), 0, r.uniform(0, 25), r.uniform(-5, 5), 0,
                    r.uniform(3, 80), r.uniform(-10, 10), r.uniform(4, 28))
            label = "sensor_fault"
        else:  # PMS5003T saturated or unplugged fan
            x = row(r.uniform(0, 9), r.uniform(-2, 2), 0, r.uniform(0, 25), r.uniform(-5, 5), 0,
                    r.choice([999.0, 1000.0, r.uniform(950, 1000)]), r.uniform(500, 3000), r.uniform(4, 28))
            label = "sensor_fault"
        X.append(x)
        y.append(label)
    return X, y


def synth_damp_pm(n: int, seed: int) -> tuple[list[list[float]], list[str]]:
    """SCENARIO pattern the base model never sees: a damp basement. Optical PM sensors such
    as the PMS5003T over-read in very humid air, so PM2.5 climbs with no CO, gas or heat.
    The truth an officer would record is a sensor artefact, not smoke. Used by #15 to show
    the learning loop fixing a blind spot."""
    r = random.Random(seed)
    X = []
    for _ in range(n):
        co, pm, temp = r.uniform(0, 9), r.uniform(160, 600), r.uniform(4, 20)
        X.append([co, r.uniform(-2, 2), 0, r.uniform(0, 25), r.uniform(-5, 5), 0,
                  pm, r.uniform(-20, 40), temp, r.uniform(88, 100),
                  len(signals(co, False, False, pm))])
    return X, ["sensor_fault"] * n


OFFICER_WEIGHT = 25  # one officer decision outweighs many synthetic rows


def train(seed: int = 7, n: int = 4000, extra: tuple[list, list] | None = None) -> RandomForestClassifier:
    """`extra` = officer-labelled (features, label) pairs from the #15 learning loop."""
    X, y = synth(n, seed)
    w = [1.0] * len(X)
    if extra and extra[0]:
        X, y = X + list(extra[0]), y + list(extra[1])
        w += [float(OFFICER_WEIGHT)] * len(extra[0])
    # A small forest generalises from a dozen officer cases far more reliably than one tree
    # (a single tree's gain on the held-out pattern swung between 76% and 97% with the weighting).
    return RandomForestClassifier(n_estimators=50, max_depth=8, min_samples_leaf=3, random_state=seed,
                                  n_jobs=1).fit(X, y, sample_weight=w)


def holdout_accuracy(seed: int = 11) -> float:
    """Accuracy on held-out SYNTHETIC events. The classes are separable by construction,
    so a high score only shows the model learned the scenario rules, not real-world accuracy."""
    model = train(seed=seed)
    X, y = synth(1500, seed + 1000)
    return float(model.score(X, y))


# ---------------------------------------------------------------- assessor

@dataclass
class Assessor:
    model: RandomForestClassifier
    version: str
    prev_env: dict = field(default_factory=dict)  # node_id -> last shelter_env event
    last_features: list | None = None  # features of the last shelter_env assessed (for #15 training)

    ESCALATE_BELOW = 0.6  # confidence under which the officer decides
    UNKNOWN_BELOW = 0.55

    @classmethod
    def trained(cls, seed: int = 7, n: int = 4000, extra: tuple[list, list] | None = None) -> "Assessor":
        k = len(extra[0]) if extra else 0
        return cls(train(seed, n, extra), f"rf50-d8-s{seed}-n{n}+guards-v2" + (f"+officer-{k}" if k else ""))

    def fresh(self) -> "Assessor":
        """Same trained model, no per-node history."""
        return Assessor(self.model, self.version)

    def assess(self, ev: dict, kind: str | None = None) -> dict:
        t = ev["type"]
        self.last_features = None
        if t == "shelter_env":
            return self._env(ev)
        if t in ("road_blocked", "debris"):
            # Severity 3, so no escalation: avoiding a road is the safe direction, and
            # routing should act on it at once rather than wait for the officer.
            return self._out("real_event", 3, 0.8, [f"{t.replace('_', ' ')}, reported by {ev['node']}"])
        if t == "passage_confirmed":
            return self._out("real_event", 1, 0.8, [f"passage confirmed at {ev['node']}"])
        if t == "gnss_interference":
            return self._out("real_event", 3, 0.7, ["GNSS signal drop"])
        if t == "shelter_status":
            full = ev.get("space_left") == 0
            return self._out("real_event" if full else "normal", 3 if full else 1, 0.9,
                             ["shelter full"] if full else [f"{ev.get('space_left')} places left"])
        if t == "node_silent":
            sev = 3 if kind == "shelter" else 2
            return self._out("unknown", sev, 0.5, [f"silent for {ev.get('silent_s')} s"])
        if t == "node_back":
            return self._out("normal", 1, 0.9, ["node reporting again"])
        if t == "heartbeat":
            return self._out("normal", 1, 0.9, ["heartbeat"])
        return self._out("unknown", 1, 0.5, [f"no rule for {t}"])

    def _env(self, ev: dict) -> dict:
        prev = self.prev_env.get(ev["node_id"])
        x = features(ev, prev)
        self.last_features = x
        self.prev_env[ev["node_id"]] = ev
        probs = dict(zip(self.model.classes_, self.model.predict_proba([x])[0]))
        label = str(max(probs, key=probs.get))
        conf = float(probs[label])
        co, pm = ev.get("co_ppm"), ev.get("pm25")
        sig = signals(co, ev.get("gas"), ev.get("gas_alarm"), pm)
        co_rate = x[1]

        # Guards: explicit rules the model cannot override. Each names the signal it rests on,
        # so the reasons lead with it and list only the other signals after ("also ...").
        lead, named = None, None
        if ev.get("gas_alarm"):
            label, conf = "real_event", max(conf if label == "real_event" else 0.0, 0.9)
            lead, named = "certified gas detector tripped", "certified detector"
        elif sig == ["MQ-5"]:
            label, conf = "sensor_fault", max(conf if label == "sensor_fault" else 0.0, 0.75)
            lead, named = "MQ-5 alone: suspected fault until a second signal agrees", "MQ-5"
        elif co_rate > CO_MAX_RATE and len(sig) <= 1:
            label, conf = "sensor_fault", max(conf if label == "sensor_fault" else 0.0, 0.8)
            lead, named = f"CO jumped {co_rate:.0f} ppm/min with nothing else: implausible", "CO"
        elif sig == ["CO"] and co_rate <= CO_MAX_RATE:
            # The electrochemical cell is the trusted signal: a plausible CO reading counts
            # on its own (the second-signal rule is for the drift-prone MQ-5).
            label, conf = "real_event", max(conf if label == "real_event" else 0.0, 0.75)
            lead, named = "electrochemical CO above warning level", "CO"
        elif conf < self.UNKNOWN_BELOW:
            label = "unknown"
            lead = "model unsure"

        others = [x_ for x_ in sig if x_ != named]
        if lead:
            reasons = [lead] + ([f"also {', '.join(others)}"] if others else [])
        else:
            reasons = [" + ".join(sig) if sig else "no hazard signals"]
        sev = self._severity(ev, sig) if label == "real_event" else (2 if label == "sensor_fault" else 1)
        if label == "real_event" and co is not None and co_rate > 0 and co >= CO_WARN:
            reasons.append(f"CO rising {co_rate:.1f} ppm/min")
        return self._out(label, sev, conf, reasons)

    @staticmethod
    def _severity(ev: dict, sig: list[str]) -> int:
        co, pm = ev.get("co_ppm") or 0, ev.get("pm25") or 0
        if ev.get("gas_alarm") or co >= CO_DANGER:
            return 5
        if co >= CO_HIGH or pm >= PM_HEAVY or (len(sig) >= 2 and "MQ-5" in sig):
            return 4
        if co >= CO_WARN or pm >= PM_SMOKE:
            return 3
        return 2

    def _out(self, label: str, severity: int, conf: float, reasons: list[str]) -> dict:
        escalate = label == "unknown" or conf < self.ESCALATE_BELOW or (label == "real_event" and severity >= 4)
        return {"label": label, "severity": severity, "conf": round(conf, 2), "escalate": escalate,
                "source": "local", "model": self.version, "reasons": reasons}


if __name__ == "__main__":
    print(f"held-out accuracy on SYNTHETIC events: {holdout_accuracy():.3f} (not a real-world accuracy)")
