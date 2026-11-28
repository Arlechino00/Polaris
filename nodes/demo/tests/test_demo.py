"""#19 demo tooling: archiving a run must never touch committed samples or the replay counter."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from demo import archive  # noqa: E402


def test_archive_moves_runtime_files_only(tmp_path):
    build, out, ui = tmp_path / "build", tmp_path / "out", tmp_path / "ui"
    (build / "sim").mkdir(parents=True)
    (build / "sim" / "node1_k9.seq").write_text("42")       # replay counter: must stay
    (build / "node_events.jsonl").write_text("{}\n")
    (out / "sample").mkdir(parents=True)
    (out / "sample" / "places.geojson").write_text("{}")    # committed sample: must stay
    (out / "places.geojson").write_text("{}")               # engine output: moves
    ui.mkdir()
    (ui / "decisions.jsonl").write_text("{}\n")             # console runtime file: moves
    (ui / "escalation_decisions.jsonl").write_text("{}\n")  # console runtime file: moves
    (ui / "alert_ellipse.json").write_text("{}")            # Galileo CAMF audit: must stay
    (ui / "registry.jsonl").write_text("{}\n")              # officer register: must stay
    (ui / "registry_restricted.jsonl").write_text("{}\n")   # restricted register: must stay
    (ui / "overrides.jsonl").write_text("{}\n")             # L3 overrides: must stay
    dest = archive(build, out, ui)
    assert (out / "sample" / "places.geojson").exists() and (build / "sim" / "node1_k9.seq").read_text() == "42"
    assert (ui / "alert_ellipse.json").exists() and (ui / "registry.jsonl").exists()
    assert (ui / "registry_restricted.jsonl").exists() and (ui / "overrides.jsonl").exists()
    assert not (out / "places.geojson").exists() and not (build / "node_events.jsonl").exists()
    assert not (ui / "decisions.jsonl").exists() and not (ui / "escalation_decisions.jsonl").exists()
    assert (dest / "out" / "places.geojson").exists() and (dest / "ui" / "decisions.jsonl").exists()
    assert (dest / "ui" / "escalation_decisions.jsonl").exists()
    assert (dest / "node_events.jsonl").exists()
    assert archive(build, out, ui) is None  # nothing left to move
