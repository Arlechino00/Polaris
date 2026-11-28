"""Precompute replay route verdicts for the IFACE-3 consumer."""

import argparse
import json
import pickle
from collections import Counter
from pathlib import Path

if __package__:
    from .score_ladi import BUILD, MIN_CONF, ROOT, SCORE_PATH, VERDICTS, mask_verdict, write_json_atomic
else:
    from score_ladi import BUILD, MIN_CONF, ROOT, SCORE_PATH, VERDICTS, mask_verdict, write_json_atomic


def make_feature(graph, segment, predictions, from_masks=False):
    segment_id = segment["id"]
    edge = segment["edge"]
    if len(edge) != 2 or not graph.has_edge(*edge):
        raise ValueError(f"{segment_id}: {edge} is not a walk-graph edge")
    coordinates = [[float(graph.nodes[n][key]) for key in ("x", "y")] for n in edge]
    frame_id = segment["frame_id"]
    fix = segment.get("galileo_fix") or {}
    osnma = fix.get("osnma")
    s1_change = segment.get("s1_change")
    ems = segment.get("ems")
    if ems is not None:
        evidence, label = "EMS", ems["label"]
        verdict, conf = ems["verdict"], ems["conf"]
    elif frame_id is not None:
        evidence, label = "DRONE", "SIMULATED"
        if from_masks:
            verdict = mask_verdict(frame_id)["ground_truth"]
            # The mask thresholds give a deterministic category, not a model confidence.
            conf = 0.0 if verdict == "UNSURE" else 1.0
        else:
            prediction = predictions[frame_id]
            verdict, conf = prediction["verdict"], prediction["conf"]
    else:
        evidence, label = "S1", "SIMULATED"
        verdict, conf = "UNSURE", 0.0

    assert verdict in VERDICTS and 0 <= conf <= 1, (segment_id, verdict, conf)
    if conf < MIN_CONF or (evidence == "DRONE" and osnma is not True):
        verdict = "UNSURE"
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": coordinates},
        "properties": {
            "id": segment_id, "edge": edge, "frame_id": frame_id, "osnma": osnma,
            "verdict": verdict, "conf": conf, "source": "REPLAY", "label": label,
            "evidence": evidence, "s1_change": s1_change, "s1_rank": None,
        },
    }


def rank_s1(properties):
    candidates = [
        p for p in properties if p["verdict"] == "UNSURE" and p["s1_change"] is not None
    ]
    return sorted(candidates, key=lambda p: (-p["s1_change"], p["id"]))


def check_routes(segments, properties):
    assert len({p["id"] for p in properties}) == len(properties), "Duplicate segment IDs"
    for segment, p in zip(segments, properties, strict=True):
        assert isinstance(p["id"], str) and p["id"], p
        assert p["verdict"] in VERDICTS and 0 <= p["conf"] <= 1, p
        assert p["source"] in {"LIVE HW", "REPLAY", "SCENARIO"}, p
        assert p["label"] in {"SCENARIO", "SIMULATED", "REAL DATA"}, p
        assert p["osnma"] is None or type(p["osnma"]) is bool, p
        assert p["frame_id"] is None or isinstance(p["frame_id"], str), p
        assert p["s1_change"] is None or 0 <= p["s1_change"] <= 1, p
        assert p["verdict"] == "UNSURE" or p["conf"] >= MIN_CONF, p
        if segment.get("ems") is not None:
            assert p["evidence"] == "EMS", p
        elif p["frame_id"] is not None:
            assert p["evidence"] == "DRONE", p
            assert p["osnma"] is True or p["verdict"] == "UNSURE", p
        else:
            assert p["evidence"] == "S1" and p["verdict"] == "UNSURE", p
    counts = Counter(p["verdict"] for p in properties)
    missing = set(VERDICTS) - counts.keys()
    assert not missing, (
        f"Replay is missing verdicts: {', '.join(sorted(missing))}. "
        "Check the scenario or use --from-masks if model scores are inconclusive."
    )
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "out",
                        help="output directory (default: data/out)")
    parser.add_argument("--from-masks", action="store_true",
                        help="use RescueNet mask thresholds for drone verdicts")
    args = parser.parse_args()

    segments = json.loads(Path(__file__).with_name("scenario_routes.json").read_text(
        encoding="utf-8"
    ))["segments"]
    predictions = {}
    if not args.from_masks:
        if not SCORE_PATH.is_file():
            parser.error(f"{SCORE_PATH} is missing. Run score_ladi.py or pass --from-masks.")
        predictions = json.loads(SCORE_PATH.read_text(encoding="utf-8"))["predictions"]
    # This pickle is a local build artifact, separate from the downloaded frames and masks.
    with (BUILD / "walk_galati.pkl").open("rb") as stream:
        graph = pickle.load(stream)

    features = [make_feature(graph, segment, predictions, args.from_masks) for segment in segments]
    properties = [feature["properties"] for feature in features]
    counts = check_routes(segments, properties)
    for rank, p in enumerate(rank_s1(properties), start=1):
        p["s1_rank"] = rank
    out = args.out / "routes.geojson"
    write_json_atomic(out, {"type": "FeatureCollection", "features": features})
    mode = "RescueNet masks" if args.from_masks else "LADI-v2 scores"
    summary = ", ".join(f"{counts[verdict]} {verdict}" for verdict in VERDICTS)
    print(f"Wrote {out} using {mode} ({summary})")


if __name__ == "__main__":
    main()
