"""Score LADI-v2 whole-frame predictions against RescueNet validation masks."""

import json
import os
from collections import Counter
from itertools import batched
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "data" / "build"
RESCUENET = Path(os.environ.get("RESCUENET_DIR", "data/raw/rescuenet"))
SCORE_PATH = BUILD / "ladi_score.json"
MODEL_ID = "MITLL/LADI-v2-classifier-small"
VERDICTS = ("CLEAR", "BLOCKED", "UNSURE")
MIN_CONF = 0.7
BLOCKED_PROXY = "max(roads_damage, 0.5 * roads_any * max(debris_any, flooding_any))"
CLEAR_CONF = "min(roads_any, 1 - blocked_probability)"


def write_json_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=path.name + ".",
        suffix=".tmp", delete=False,
    )
    temporary = Path(stream.name)
    try:
        with stream:
            json.dump(data, stream, indent=2, allow_nan=False)
            stream.write("\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def mask_verdict(frame_id):
    from PIL import Image

    if not frame_id or Path(frame_id).name != frame_id or ":" in frame_id:
        raise ValueError(f"Invalid RescueNet frame stem: {frame_id!r}")
    path = RESCUENET / "val-label-img" / f"{frame_id}_lab.png"
    with Image.open(path, formats=["PNG"]) as mask:
        if mask.mode not in {"L", "P"}:
            raise ValueError(f"{path}: expected single-channel class IDs, got {mask.mode}")
        clear, blocked = mask.histogram()[7:9]
    total = clear + blocked
    ratio = blocked / total if total else None
    verdict = "UNSURE"
    if ratio is not None:
        if ratio >= 0.3:
            verdict = "BLOCKED"
        elif ratio < 0.1:
            verdict = "CLEAR"
    return {
        "ground_truth": verdict,
        "road_pixels": total,
        "blocked_road_pixels": blocked,
        "blocked_road_fraction": ratio,
    }


def score_frame(labels):
    # Debris and flooding can occur away from roads, so they only temper CLEAR.
    indirect = 0.5 * labels["roads_any"] * max(labels["debris_any"], labels["flooding_any"])
    blocked = max(labels["roads_damage"], indirect)
    clear = min(labels["roads_any"], 1 - blocked)
    conf = max(blocked, clear)
    verdict = "UNSURE"
    if conf >= MIN_CONF:
        verdict = "BLOCKED" if blocked > clear else "CLEAR"
    return {"verdict": verdict, "conf": conf, "blocked_probability": blocked}


def main():
    # Keep model downloads and Hugging Face logs with the generated build data.
    os.environ.setdefault("HF_HOME", str(BUILD / "huggingface"))
    import torch
    from PIL import Image
    from transformers import AutoImageProcessor, AutoModelForImageClassification

    started = perf_counter()
    images = sorted((RESCUENET / "val-org-img").glob("*.jpg"))
    if len(images) != 449:
        raise ValueError(f"Expected 449 RescueNet validation JPGs, found {len(images)}")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    hardware = torch.cuda.get_device_name() if device == "cuda" else "CPU"
    print(f"{MODEL_ID} on {hardware} ({device})", flush=True)
    load_started = perf_counter()
    hub = dict(cache_dir=BUILD / "huggingface" / "hub", token=False, trust_remote_code=False)
    processor = AutoImageProcessor.from_pretrained(MODEL_ID, backend="pil", use_fast=False, **hub)
    model = AutoModelForImageClassification.from_pretrained(
        MODEL_ID, use_safetensors=True, **hub,
    ).eval().to(device)
    load_seconds = perf_counter() - load_started

    predictions = {}
    infer_started = perf_counter()
    with torch.inference_mode():
        for batch in batched(images, 4):
            frames = []
            for path in batch:
                with Image.open(path, formats=["JPEG"]) as image:
                    frames.append(image.convert("RGB"))
            inputs = processor(images=frames, return_tensors="pt").to(device)
            rows = model(**inputs).logits.sigmoid().cpu().tolist()
            for path, row in zip(batch, rows, strict=True):
                labels = {model.config.id2label[i]: value for i, value in enumerate(row)}
                predictions[path.stem] = {"ladi_scores": labels, **score_frame(labels)}
            if len(predictions) % 100 == 0 or len(predictions) == len(images):
                print(f"Scored {len(predictions)}/{len(images)} frames", flush=True)
    infer_seconds = perf_counter() - infer_started

    mask_started = perf_counter()
    pairs = Counter()
    for frame_id, prediction in predictions.items():
        prediction.update(mask_verdict(frame_id))
        pairs[prediction["ground_truth"], prediction["verdict"]] += 1
    mask_seconds = perf_counter() - mask_started
    matrix = {actual: {pred: pairs[actual, pred] for pred in VERDICTS} for actual in VERDICTS}
    correct = sum(pairs[label, label] for label in VERDICTS)
    accuracy = correct / len(images)
    report = {
        "model": MODEL_ID,
        "model_revision": getattr(model.config, "_commit_hash", None),
        "device": device,
        "hardware": hardware,
        "image_count": len(images),
        "accuracy": accuracy,
        "correct": correct,
        "confusion_matrix_rows_actual_columns_predicted": matrix,
        "mapping": {"blocked_probability": BLOCKED_PROXY, "clear_conf": CLEAR_CONF,
                    "minimum_confidence": MIN_CONF},
        "timing_seconds": {
            "model_load": load_seconds, "image_decode_and_inference": infer_seconds,
            "mask_scoring": mask_seconds, "total_before_write": perf_counter() - started,
        },
        "predictions": predictions,
    }
    write_json_atomic(SCORE_PATH, report)
    print(f"Accuracy {accuracy:.2%} ({correct}/{len(images)}). Wrote {SCORE_PATH}")


if __name__ == "__main__":
    main()
