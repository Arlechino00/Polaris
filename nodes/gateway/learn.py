"""#15: does retraining on officer decisions help, and does it break anything?

Reports accuracy before and after retraining on two HELD-OUT synthetic sets:
  synthetic: the base scenario mix (must not regress)
  pattern:   the damp-basement PM artefact the base model never saw (should improve)
Officer decisions come from a recorded decisions file, or, with --demo, from
`n_officer` simulated officer corrections of the damp-basement pattern (SCENARIO).

    .venv/bin/python learn.py --demo
    .venv/bin/python learn.py --build ../../data/build
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from assess import synth, synth_damp_pm, train


def _acc(model, X, y) -> float:
    return float(model.score(X, y))


def report(n_officer: int = 12, seed: int = 7, extra: tuple[list, list] | None = None) -> dict:
    if extra is None:  # simulated officer: corrects n cases of the damp-basement pattern
        extra = synth_damp_pm(n_officer, seed + 500)
    base, retrained = train(seed), train(seed, extra=extra)
    Xs, ys = synth(1500, seed + 1000)
    Xp, yp = synth_damp_pm(300, seed + 2000)
    return {
        "officer_cases": len(extra[0]),
        "synthetic_before": _acc(base, Xs, ys), "synthetic_after": _acc(retrained, Xs, ys),
        "pattern_before": _acc(base, Xp, yp), "pattern_after": _acc(retrained, Xp, yp),
    }


def main() -> None:
    from gateway import BUILD
    from escalation import EscalationQueue

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true", help="simulate officer corrections (SCENARIO)")
    ap.add_argument("--build", default=str(BUILD))
    a = ap.parse_args()
    extra = None if a.demo else EscalationQueue(Path(a.build)).training_data()
    r = report(extra=extra)
    print(json.dumps(r, indent=2))
    print(f"held-out synthetic: {r['synthetic_before']:.3f} -> {r['synthetic_after']:.3f} | "
          f"damp-basement pattern: {r['pattern_before']:.3f} -> {r['pattern_after']:.3f} "
          f"({r['officer_cases']} officer decisions). SYNTHETIC data, not real-world accuracy.")


if __name__ == "__main__":
    main()
