"""Fetch the console's offline satellite background from Copernicus (SAT-LIVE-1): one recent Sentinel-2 L2A scene.

Source: Copernicus Data Space Ecosystem (https://dataspace.copernicus.eu), Sentinel Hub Catalog + Process APIs.
1. Catalog search: every Sentinel-2 L2A scene over the Galați bbox in the last --days days; keep the least cloudy
   (the cloud figure is the scene's, for its whole 110 km tile, not just this bbox).
2. Process API: that one acquisition date, rendered true colour as a single JPEG in EPSG:3857 so it lines up
   with the map, at about 10 m per pixel.
Licence: Copernicus Sentinel data are free and open; credit "Contains modified Copernicus Sentinel data <year>".
The image stays local (ui/public/sat/ is gitignored) and the console stays offline: fetch once before the demo.
It writes s2.jpg + s2.json beside the 2024 EOX mosaic (fetch_imagery.py: tiles + imagery.json), which stays as the
offline backup: the console shows Sentinel-2 when s2.json is there, else the mosaic. A failed fetch writes nothing,
so the last good scene stays.
10 m pixels cannot show doors, cars or damage, and the image is days old, not live.

Credentials: a free CDSE OAuth client (dashboard: https://shapps.dataspace.copernicus.eu/dashboard/ → User settings
→ OAuth clients). Put it in ~/.config/cassini/cdse.env (chmod 600), never in the repo:
    CDSE_CLIENT_ID=...
    CDSE_CLIENT_SECRET=...
Environment variables of the same names override the file. Nothing here prints them.

Usage: python3 ui/tools/fetch_sentinel2.py [--days 30] [--max-cloud 60] [--out ui/public/sat]
"""
import argparse
import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

BBOX = (27.96, 45.39, 28.12, 45.48)  # W, S, E, N: the mapped Galați area (same as ui/src/checks.js AREA)
TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
CATALOG_URL = "https://sh.dataspace.copernicus.eu/api/v1/catalog/1.0.0/search"
PROCESS_URL = "https://sh.dataspace.copernicus.eu/api/v1/process"
CREDS = os.path.expanduser("~/.config/cassini/cdse.env")
GROUND_M = 10  # Sentinel-2 true-colour bands are 10 m
EVALSCRIPT = """//VERSION=3
function setup() { return { input: ["B02", "B03", "B04", "dataMask"], output: { bands: 3, sampleType: "AUTO" } } }
function evaluatePixel(s) { return [2.5 * s.B04, 2.5 * s.B03, 2.5 * s.B02] }
"""


def credentials():
    vals = {}
    if os.path.exists(CREDS):
        if os.stat(CREDS).st_mode & 0o077:
            sys.exit(f"{CREDS} is readable by others: run chmod 600 {CREDS}")
        with open(CREDS, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    vals[k.strip()] = v.strip().strip('"').strip("'")
    cid = os.environ.get("CDSE_CLIENT_ID") or vals.get("CDSE_CLIENT_ID")
    secret = os.environ.get("CDSE_CLIENT_SECRET") or vals.get("CDSE_CLIENT_SECRET")
    if not cid or not secret:
        sys.exit(f"No CDSE OAuth client: set CDSE_CLIENT_ID and CDSE_CLIENT_SECRET in {CREDS} (see this file's docstring)")
    return cid, secret


def post(url, body, headers, raw=False):
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
    except urllib.error.HTTPError as e:  # the body names the problem (bad client, quota, no data); it never echoes the secret
        sys.exit(f"{url} answered HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:400]}")
    return data if raw else json.loads(data)


def token(cid, secret):
    body = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": cid, "client_secret": secret}).encode()
    return post(TOKEN_URL, body, {"Content-Type": "application/x-www-form-urlencoded"})["access_token"]


def merc(lon, lat):
    r = 6378137.0
    return r * math.radians(lon), r * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def pick_scene(features):
    """Least cloudy; among equals, the most recent."""
    usable = [f for f in features if f.get("properties", {}).get("eo:cloud_cover") is not None]
    if not usable:
        return None
    return min(usable, key=lambda f: (round(f["properties"]["eo:cloud_cover"], 1), -datetime.fromisoformat(f["properties"]["datetime"].replace("Z", "+00:00")).timestamp()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30, help="look back this many days for a scene")
    ap.add_argument("--max-cloud", type=float, default=60, help="ignore scenes cloudier than this (per cent, whole tile)")
    ap.add_argument("--out", default=os.path.join("ui", "public", "sat"))
    a = ap.parse_args()

    auth = {"Authorization": f"Bearer {token(*credentials())}", "Content-Type": "application/json"}
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=a.days)
    found = post(CATALOG_URL, json.dumps({
        "collections": ["sentinel-2-l2a"], "bbox": list(BBOX), "limit": 100,
        "datetime": f"{since:%Y-%m-%dT%H:%M:%SZ}/{now:%Y-%m-%dT%H:%M:%SZ}",
        "filter": {"op": "<=", "args": [{"property": "eo:cloud_cover"}, a.max_cloud]}, "filter-lang": "cql2-json",
        "fields": {"include": ["id", "properties.datetime", "properties.eo:cloud_cover"], "exclude": ["geometry", "assets", "links"]},
    }).encode(), auth).get("features", [])
    scene = pick_scene(found)
    if scene is None:
        sys.exit(f"No Sentinel-2 L2A scene at or under {a.max_cloud:g} % cloud in the last {a.days} days; try --days 60 or --max-cloud 90")
    when = datetime.fromisoformat(scene["properties"]["datetime"].replace("Z", "+00:00"))
    cloud = scene["properties"]["eo:cloud_cover"]
    print(f"{len(found)} scenes in the last {a.days} days; using {when:%Y-%m-%d %H:%MZ}, {cloud:.0f} % cloud ({scene['id']})")

    (x0, y0), (x1, y1) = merc(BBOX[0], BBOX[1]), merc(BBOX[2], BBOX[3])
    ground_w = (BBOX[2] - BBOX[0]) * 111320 * math.cos(math.radians((BBOX[1] + BBOX[3]) / 2))
    width = min(2500, round(ground_w / GROUND_M))  # the Process API caps one side at 2500 px
    height = round(width * (y1 - y0) / (x1 - x0))
    day0 = when.replace(hour=0, minute=0, second=0, microsecond=0)
    jpg = post(PROCESS_URL, json.dumps({
        "input": {
            "bounds": {"bbox": [x0, y0, x1, y1], "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/3857"}},
            "data": [{"type": "sentinel-2-l2a", "dataFilter": {
                "timeRange": {"from": f"{day0:%Y-%m-%dT%H:%M:%SZ}", "to": f"{day0 + timedelta(days=1):%Y-%m-%dT%H:%M:%SZ}"},
                "mosaickingOrder": "leastCC"}}],
        },
        "output": {"width": width, "height": height, "responses": [{"identifier": "default", "format": {"type": "image/jpeg"}}]},
        "evalscript": EVALSCRIPT,
    }).encode(), {**auth, "Accept": "image/jpeg"}, raw=True)

    os.makedirs(a.out, exist_ok=True)
    tmp = os.path.join(a.out, "s2.jpg.part")  # write, then swap: a half-written image never replaces the last good one
    with open(tmp, "wb") as fh:
        fh.write(jpg)
    os.replace(tmp, os.path.join(a.out, "s2.jpg"))
    meta = {"kind": "image", "file": "s2.jpg", "source": "Copernicus Sentinel-2 L2A (CDSE)", "scene": scene["id"],
            "date": f"{when:%Y-%m-%d}", "acquired": f"{when:%Y-%m-%dT%H:%M:%SZ}", "cloud_cover": round(cloud, 1),
            "cloud_scope": "whole tile", "bbox": list(BBOX), "width": width, "height": height, "ground_m": GROUND_M,
            "fetched_at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "label": "REAL DATA", "licence": "Copernicus free and open data",
            "attribution": f"Contains modified Copernicus Sentinel data {when:%Y}"}
    with open(os.path.join(a.out, "s2.json.part"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=1)
    os.replace(os.path.join(a.out, "s2.json.part"), os.path.join(a.out, "s2.json"))
    print(f"wrote {a.out}/s2.jpg ({width}x{height}, {len(jpg) // 1024} KB) and s2.json")


if __name__ == "__main__":
    assert pick_scene([{"properties": {"datetime": "2026-11-01T09:00:00Z", "eo:cloud_cover": 5}},
                       {"properties": {"datetime": "2026-11-20T09:00:00Z", "eo:cloud_cover": 5}},
                       {"properties": {"datetime": "2026-11-25T09:00:00Z", "eo:cloud_cover": 40}}])["properties"]["datetime"].startswith("2026-11-20")
    main()
