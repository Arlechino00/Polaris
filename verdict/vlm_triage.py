"""Precompute local VLM triage notes for UNSURE drone frames (ROUTE-1).

Runs a compact local vision-language model (default: HuggingFaceTB/SmolVLM-500M-Instruct) on the
GPU over RescueNet frames referenced by verdict/scenario_routes.json and writes
verdict/triage_notes.json so precompute.py stays fast and deterministic.

Frames remain unmodified (RescueNet CC BY-NC-ND); notes are advisory text for officers.
Usage:
  python verdict/vlm_triage.py --unsure-only
"""

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCENARIO_PATH = Path(__file__).with_name("scenario_routes.json")
OUT_PATH = Path(__file__).with_name("triage_notes.json")
DEFAULT_DATA = Path(os.environ.get("RESCUENET_DIR", r"D:\Projects\cassini-data\raw\rescuenet"))
DEFAULT_MODEL = "HuggingFaceTB/SmolVLM-500M-Instruct"

PROMPT = (
    "Describe the road condition and any visible debris, standing water, vehicles, "
    "or damaged buildings in this aerial photo in two short sentences."
)


def select_frame_ids(scenario, unsure_only=True):
    ids = []
    for seg in scenario["segments"]:
        fid = seg.get("frame_id")
        if not fid:
            continue
        osnma = (seg.get("galileo_fix") or {}).get("osnma")
        if not unsure_only or osnma is not True:
            if fid not in ids:
                ids.append(fid)
    return ids


def run_vlm(frame_ids, img_dir, model_id, max_edge=768):
    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.bfloat16 if device == "cuda" else torch.float32
    print(f"Loading {model_id} on {device} ({dtype})...")
    processor = AutoProcessor.from_pretrained(model_id)
    model = AutoModelForImageTextToText.from_pretrained(model_id, dtype=dtype).to(device)
    model.eval()

    notes = {}
    for fid in frame_ids:
        img_path = img_dir / f"{fid}.jpg"
        if not img_path.is_file():
            raise FileNotFoundError(f"Missing RescueNet frame: {img_path}")
        img = Image.open(img_path).convert("RGB")
        if max(img.size) > max_edge:
            img.thumbnail((max_edge, max_edge))

        messages = [{
            "role": "user",
            "content": [
                {"type": "image", "image": img},
                {"type": "text", "text": PROMPT},
            ],
        }]
        text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = processor(text=[text], images=[img], return_tensors="pt").to(device)
        with torch.no_grad():
            generated = model.generate(**inputs, max_new_tokens=80, do_sample=False)
        trimmed = generated[:, inputs.input_ids.shape[1]:]
        note = processor.batch_decode(trimmed, skip_special_tokens=True)[0].strip()
        note = " ".join(note.split())
        notes[fid] = note
        print(f"  [{fid}] {note}")
    return notes, device


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=DEFAULT_DATA, help="RescueNet root directory")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--out", type=Path, default=OUT_PATH)
    ap.add_argument("--unsure-only", action="store_true", help="only frames with osnma != true")
    args = ap.parse_args()

    scenario = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
    frame_ids = select_frame_ids(scenario, unsure_only=args.unsure_only)
    notes, device = run_vlm(frame_ids, args.data / "val-org-img", args.model)

    payload = {
        "model": args.model,
        "device": device,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "label": "SIMULATED",
        "credit": "RescueNet validation frames (CC BY-NC-ND, Florida proxy; frames unmodified)",
        "notes": notes,
    }
    args.out.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(notes)} triage notes -> {args.out}")


if __name__ == "__main__":
    main()
