"""Precompute replay route verdicts for the IFACE-3 consumer."""

import argparse
import json
import pickle
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

if __package__:
    from .score_ladi import BUILD, MIN_CONF, ROOT, SCORE_PATH, VERDICTS, mask_verdict, write_json_atomic
else:
    from score_ladi import BUILD, MIN_CONF, ROOT, SCORE_PATH, VERDICTS, mask_verdict, write_json_atomic

NODE_VERDICTS = {"road_blocked": "BLOCKED", "debris": "BLOCKED", "passage_confirmed": "CLEAR"}
CONFLICT_WINDOW = timedelta(minutes=15)
MAX_AGE = timedelta(minutes=60)
TRIAGE_PATH = Path(__file__).with_name("triage_notes.json")


ALLOWED_SOURCES = {"LIVE HW", "REPLAY", "SCENARIO", "LADI-v2 (RescueNet)", "RescueNet masks"}


def make_feature(graph, segment, predictions, from_masks=False):
    segment_id = segment["id"]
    edge = segment.get("edge")
    if isinstance(edge, list) and len(edge) == 2 and graph.has_edge(*edge):
        coordinates = [[float(graph.nodes[n][key]) for key in ("x", "y")] for n in edge]
        out_edge = edge
    elif segment.get("coordinates"):
        coordinates = segment["coordinates"]
        out_edge = None
    else:
        raise ValueError(f"{segment_id}: {edge} is not a walk-graph edge and no coordinates fallback")
    frame_id = segment["frame_id"]
    fix = segment.get("galileo_fix") or {}
    osnma = fix.get("osnma")
    s1_change = segment.get("s1_change")
    ems = segment.get("ems")
    source = "REPLAY"
    if ems is not None:
        evidence, label = "EMS", ems["label"]
        verdict, conf = ems["verdict"], ems["conf"]
    elif frame_id is not None:
        evidence, label = "DRONE", "SIMULATED"
        if from_masks:
            source = "RescueNet masks"
            verdict = mask_verdict(frame_id)["ground_truth"]
            # The mask thresholds give a deterministic category, not a model confidence.
            conf = 0.0 if verdict == "UNSURE" else 1.0
        else:
            source = "LADI-v2 (RescueNet)"
            prediction = predictions[frame_id]
            verdict, conf = prediction["verdict"], prediction["conf"]
    else:
        evidence, label = "S1", "SIMULATED"
        verdict, conf = "UNSURE", 0.0

    assert verdict in VERDICTS and 0 <= conf <= 1, (segment_id, verdict, conf)
    if conf < MIN_CONF or (evidence == "DRONE" and osnma is not True):
        # an unauthenticated frame keeps its reading but never shows decisive confidence (reads as a contradiction)
        verdict, conf = "UNSURE", min(conf, round(MIN_CONF - 0.01, 2))
    conf = round(float(conf), 4)
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": coordinates},
        "properties": {
            "id": segment_id, "edge": out_edge, "frame_id": frame_id, "osnma": osnma,
            "verdict": verdict, "conf": conf, "source": source, "label": label,
            "evidence": evidence, "node": None, "obs_ts": None,
            "s1_change": s1_change, "s1_rank": None, "drone_rank": None,
            "triage_note": None,
        },
    }


def rank_s1(properties):
    candidates = [
        p for p in properties if p["verdict"] == "UNSURE" and p["s1_change"] is not None
    ]
    return sorted(candidates, key=lambda p: (-p["s1_change"], p["id"]))


def parse_time(value):
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)


def apply_events(scenario, properties, events, now=None):
    """Fuse authenticated observations and rank the flight queue.

    s1_rank stays the S1-only rank among UNSURE segments with change scores.
    """
    edge_map = scenario["edge_map"]
    edges_by_node = edge_map["nodes"]
    owners = {segment: node for node, edges in edges_by_node.items() for segment in edges.values()}
    timeline = sorted(
        ((parse_time(event["rx_ts"]), event) for event in events if event.get("auth") == "ok"),
        key=lambda entry: entry[0],
    )
    if now is None and timeline:
        now = timeline[-1][0]

    observations, silent = {}, {}
    interference, priority = set(), set()
    for time, event in timeline:
        if time > now:
            break
        node, kind = event["node"], event["type"]
        edges = edges_by_node.get(node, {})
        if kind in {"node_silent", "node_back", "gnss_interference"}:
            priority.update(edges.values())
            if kind == "node_silent":
                silent[node] = event["rx_ts"]
            elif kind == "node_back":
                silent.pop(node, None)
            else:
                interference.add(node)
            continue

        verdict = NODE_VERDICTS.get(kind)
        if kind in {"assess", "assess.escalate", "escalate", "sensor_fault"}:
            if event.get("officer_confirmed") is True:
                verdict = event.get("verdict")
        if verdict not in VERDICTS or not event.get("edge"):
            continue
        edge_key = ",".join(str(event["edge"][part]) for part in ("u", "v", "key"))
        segment = edges.get(edge_key)
        if segment is not None:
            priority.add(segment)
            previous = observations.get(segment)
            if previous is None or time > previous[0] or verdict == "BLOCKED":
                observations[segment] = (time, verdict, event["rx_ts"])

    for segment, p in zip(scenario["segments"], properties, strict=True):
        evidence = p["evidence"]
        node = owners.get(p["id"])
        if evidence == "EMS":
            p["obs_ts"] = segment["ems"].get("time")
        elif node in silent:
            p.update(verdict="UNSURE", conf=0.0, evidence="NODE", node=node,
                     obs_ts=silent[node], label=edge_map["label"])
        else:
            drone_time = None
            trusted_drone = False
            if evidence == "DRONE":
                p["obs_ts"] = (segment.get("galileo_fix") or {}).get("time")
                if p["obs_ts"] is not None:
                    drone_time = parse_time(p["obs_ts"])
                if drone_time is not None and now is not None and drone_time > now:
                    p.update(verdict="UNSURE", conf=0.0, evidence="S1", obs_ts=None)
                    drone_time = None
                trusted_drone = (
                    drone_time is not None and p["osnma"] is True and node not in interference
                )
                if not trusted_drone:
                    p["verdict"] = "UNSURE"

            observation = observations.get(p["id"])
            if observation is not None:
                node_time, node_verdict, obs_ts = observation
                conflict = (
                    trusted_drone and {node_verdict, p["verdict"]} == {"BLOCKED", "CLEAR"}
                    and abs(node_time - drone_time) <= CONFLICT_WINDOW
                )
                if not trusted_drone or node_time >= drone_time:
                    p.update(verdict=node_verdict, conf=float(node_verdict != "UNSURE"),
                             evidence="NODE", node=node, obs_ts=obs_ts, label=edge_map["label"])
                if conflict:
                    p["verdict"] = "UNSURE"

        if now is not None and p["obs_ts"] is not None and now - parse_time(p["obs_ts"]) > MAX_AGE:
            p["verdict"] = "UNSURE"

    queue = sorted((p for p in properties if p["id"] in priority), key=lambda p: p["id"])
    queue.extend(p for p in rank_s1(properties) if p["id"] not in priority)
    for rank, p in enumerate(queue, start=1):
        p["drone_rank"] = rank


def check_routes(segments, properties, require_all=True):
    assert len({p["id"] for p in properties}) == len(properties), "Duplicate segment IDs"
    for segment, p in zip(segments, properties, strict=True):
        assert isinstance(p["id"], str) and p["id"], p
        assert p["verdict"] in VERDICTS and 0 <= p["conf"] <= 1, p
        assert p["source"] in ALLOWED_SOURCES, p
        assert p["label"] in {"SCENARIO", "SIMULATED", "REAL DATA"}, p
        assert p["osnma"] is None or type(p["osnma"]) is bool, p
        assert p["frame_id"] is None or isinstance(p["frame_id"], str), p
        assert p["s1_change"] is None or 0 <= p["s1_change"] <= 1, p
        assert p["verdict"] == "UNSURE" or p["conf"] >= MIN_CONF, p
        assert p["verdict"] != "UNSURE" or p["conf"] < MIN_CONF, p
        evidence = p["evidence"]
        assert evidence in {"EMS", "DRONE", "S1", "NODE"}, p
        assert (evidence == "EMS") == (segment.get("ems") is not None), p
        assert p["obs_ts"] is None or isinstance(p["obs_ts"], str), p
        if evidence == "NODE":
            assert isinstance(p["node"], str) and p["obs_ts"] is not None, p
        else:
            assert p["node"] is None, p
        if evidence == "DRONE":
            assert p["frame_id"] is not None, p
            assert p["osnma"] is True or p["verdict"] == "UNSURE", p
        if evidence == "S1":
            assert p["verdict"] == "UNSURE" and p["obs_ts"] is None, p
        assert p.get("triage_note") is None or isinstance(p["triage_note"], str), p
        assert p["verdict"] == "UNSURE" or p.get("triage_note") is None, p
        if require_all and segment.get("ems") is None:
            assert evidence == ("DRONE" if p["frame_id"] is not None else "S1"), p
    counts = Counter(p["verdict"] for p in properties)
    missing = set(VERDICTS) - counts.keys()
    assert not require_all or not missing, (
        f"Replay is missing verdicts: {', '.join(sorted(missing))}. "
        "Check the scenario or use --from-masks if model scores are inconclusive."
    )
    return counts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "out",
                        help="output directory (default: data/out)")
    parser.add_argument("--from-masks", action="store_true",
                        help="use RescueNet mask thresholds for drone verdicts")
    parser.add_argument("--events", type=Path, help="IFACE-2 node events JSONL")
    parser.add_argument("--now", type=parse_time,
                        help="ISO replay time (default: newest authenticated event)")
    args = parser.parse_args(argv)
    if args.now is not None and args.events is None:
        parser.error("--now requires --events")

    scenario = json.loads(Path(__file__).with_name("scenario_routes.json").read_text(
        encoding="utf-8"
    ))
    segments = scenario["segments"]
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
    if args.events is not None:
        with args.events.open(encoding="utf-8") as stream:
            apply_events(scenario, properties, (json.loads(line) for line in stream if line.strip()), args.now)
    triage_notes = (
        json.loads(TRIAGE_PATH.read_text(encoding="utf-8")).get("notes", {})
        if TRIAGE_PATH.is_file() else {}
    )
    for p in properties:  # every UNSURE path (cap, decay, conflict, silence) shows sub-decisive confidence
        if p["verdict"] == "UNSURE":
            p["conf"] = min(p["conf"], round(MIN_CONF - 0.01, 2))
            p["triage_note"] = triage_notes.get(p["frame_id"])
        else:
            p["triage_note"] = None
    counts = check_routes(segments, properties, require_all=args.events is None)
    for rank, p in enumerate(rank_s1(properties), start=1):
        p["s1_rank"] = rank
    out = args.out / "routes.geojson"
    write_json_atomic(out, {"type": "FeatureCollection", "features": features})
    mode = "RescueNet masks" if args.from_masks else "LADI-v2 scores"
    summary = ", ".join(f"{counts[verdict]} {verdict}" for verdict in VERDICTS)
    print(f"Wrote {out} using {mode} ({summary})")


if __name__ == "__main__":
    main()
