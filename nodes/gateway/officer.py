"""#15: the officer's side of the escalation loop, from a terminal (the UI does the same).

    .venv/bin/python officer.py pending
    .venv/bin/python officer.py decide S1-k1-6 confirm --officer "ISU duty officer" --note "staff smell gas"
    .venv/bin/python officer.py decide S1-k1-9 fault   --officer "ISU duty officer" --note "steam, not smoke"
    .venv/bin/python officer.py learn        # before/after accuracy from the recorded decisions

confirm = real event | fault = sensor artefact | dismiss = nothing happening.
Decisions are final and append-only; the gateway retrains on them at its next start.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from escalation import DECISIONS, EscalationQueue
from gateway import BUILD


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=str(BUILD))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pending")
    d = sub.add_parser("decide")
    d.add_argument("id")
    d.add_argument("decision", choices=sorted(DECISIONS))
    d.add_argument("--officer", required=True, help="role or name of the deciding officer")
    d.add_argument("--note", default="")
    sub.add_parser("learn")
    a = ap.parse_args()
    q = EscalationQueue(Path(a.build))

    if a.cmd == "pending":
        items = q.pending()
        if not items:
            print("no pending escalations")
        for e in items:
            ev, s = e["event"], e["event"].get("assess", {})
            print(f"{e['id']:<28} {ev['rx_ts']} {ev['node']:<4} {ev['type']:<17} {s.get('label')} sev{s.get('severity')} "
                  f"conf{s.get('conf')} | {'; '.join(s.get('reasons', []))}")
    elif a.cmd == "decide":
        print(json.dumps(q.decide(a.id, a.decision, officer=a.officer, note=a.note)))
    else:
        from learn import report

        r = report(extra=q.training_data())
        if not r["officer_cases"]:
            print("no officer decisions on shelter-environment events yet")
        print(json.dumps(r, indent=2))


if __name__ == "__main__":
    main()
