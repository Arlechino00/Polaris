"""Build ui/public/basemap/facilities.geojson from an Overpass dump: the places an officer routes people to or keeps
people away from. Data: (c) OpenStreetMap contributors, ODbL. Label on screen: REAL DATA.

Kept: hospitals (OSM amenity=hospital named "Spital..." or tagged emergency=yes), fire stations (ISU, SMURD),
ambulance stations, and fuel stations (a fire and explosion hazard next to a shelter). Clinics and police are left
out on purpose: too many pins, and they do not change a shelter decision.

Fetch (bbox 45.39,27.96,45.48,28.12):
  [out:json];(nwr["amenity"~"^(hospital|clinic|fire_station|fuel|police)$"](bbox);nwr["emergency"="ambulance_station"](bbox););out center tags;
Usage: python3 ui/tools/build_facilities.py facilities.json ui/public/basemap/facilities.geojson
"""
import json
import sys


def kind(t):
    a = t.get("amenity")
    if a == "hospital" and ("spital" in t.get("name", "").lower() or t.get("emergency") == "yes"):
        return "hospital"
    if a == "fire_station":
        return "fire"
    if t.get("emergency") == "ambulance_station":
        return "ambulance"
    if a == "fuel":
        return "fuel"
    return None


def main(src, out):
    with open(src, encoding="utf-8") as fh:
        elements = json.load(fh)["elements"]
    feats = []
    for e in elements:
        t = e.get("tags", {})
        k = kind(t)
        lon, lat = (e["lon"], e["lat"]) if e["type"] == "node" else (e.get("center", {}).get("lon"), e.get("center", {}).get("lat"))
        if not k or lon is None:
            continue
        name = t.get("name") or t.get("brand") or {"fuel": "fuel station", "fire": "fire station", "ambulance": "ambulance"}.get(k, k)
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
                      "properties": {"kind": k, "name": name, "er": t.get("emergency") == "yes"}})
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"type": "FeatureCollection", "label": "REAL DATA", "attribution": "(c) OpenStreetMap contributors, ODbL",
                   "features": feats}, fh, ensure_ascii=False, separators=(",", ":"))
    counts = {}
    for f in feats:
        counts[f["properties"]["kind"]] = counts.get(f["properties"]["kind"], 0) + 1
    print(out, counts)


if __name__ == "__main__":
    assert kind({"amenity": "hospital", "name": "Spitalul CFR"}) == "hospital"
    assert kind({"amenity": "hospital", "name": "Cabinete Medicale"}) is None
    main(sys.argv[1], sys.argv[2])
