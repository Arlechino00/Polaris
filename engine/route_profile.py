"""ROUTE-PROFILE-1: what a walking route is like on the ground, before people or couriers are sent along it.

    from route_profile import profile
    profile([[lon, lat], ...])        # coords in walking order, as engine.walk_path returns them

Inputs, loaded once per path and cached. A missing file switches that layer off: its fields read None (not sensed,
never 0), its name goes into `missing`, and it raises no flag.
  terrain    ui/public/terrain/ (elev.bin, terrain.json, lowground.geojson)   Copernicus DEM GLO-30
  roads      ui/public/basemap/road_attrs.geojson (ui/tools/build_road_attrs.py)   OSM way tags
  landcover  ui/public/basemap/landcover.geojson (properties.kind)   OSM land cover
  weather    optional {t_c, rh, rain, source}, supplied by the caller and never fetched online. The shelter nodes'
             temp_c / rh come from a PMS5003T inside the shelter: shelter air, not street weather, so not wired in.

Output (JSON-serialisable):
  length_m, climb_m, descent_m, max_grade (rise over run, steepest of up or down), steep_m (length steeper than
  STEEP_GRADE), share_unpaved, steps (flights), share_forest, share_low_ground, share_unlit, share_major_road,
  coverage {roads, surface, lit}: share of the length the data actually describes (untagged is unknown, not "fine"),
  missing: [layer, ...], flags: [{code, text, level: danger|warn|info, source}, ...] most severe first.
Shares are of the whole route length. Road shares count only explicit OSM tags: unmatched or untagged length is
unknown, see `coverage`. Climb is start -> end: the same streets walked the other way swap climb and descent.
Steps, footways and tracks only show up if the walk graph carries them: a graph built from the basemap roads alone
(motorway .. pedestrian) never routes over steps, so `steps` stays 0 there.

elev.bin is the raw GLO-30 surface model (roofs, trees), not smoothed. The grid is averaged over a GRID_SMOOTH_M box
at load, the elevation along the route again over SMOOTH_M, and grades are taken over GRADE_M, so a block of flats
beside the street does not read as a hill.
"""
import functools
import json
import math
import os

import numpy as np
import shapely
from shapely.geometry import shape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TERRAIN = os.path.join(ROOT, "ui", "public", "terrain")
ROADS = os.path.join(ROOT, "ui", "public", "basemap", "road_attrs.geojson")
LANDCOVER = os.path.join(ROOT, "ui", "public", "basemap", "landcover.geojson")

SRC_DEM = "REAL DATA (GLO-30)"
SRC_OSM = "REAL DATA (OSM)"

SAMPLE_M = 5            # route sampled every 5 m: catches a flight of steps longer than about 5 m
GRID_SMOOTH_M = 150     # grid box mean, 150 x 150 m: wider than a block of flats, narrower than the Danube bluff
SMOOTH_M = 60           # then averaged over 60 m along the route: what is left of a roof or tree edge washes out
GRADE_M = 80            # grade over 80 m: 80 flat test routes stay under 5.1 %, the bluff still reads 8.7 %
HYST_M = 3              # rises and dips under 3 m are ignored: about GLO-30's vertical noise in built-up areas
STEEP_GRADE = 0.08      # 8 %: steeper than a 1:12 wheelchair ramp, hard with a stretcher or a pram
DANGER_GRADE = 0.15     # 15 %: hard to hold a stretcher or a wheelchair on, and treacherous on ice
STEEP_WARN_M = 50       # at least 50 m that steep before it is worth a line
CLIMB_WARN_M = 15       # 15 m up (about 5 storeys) within CLIMB_WINDOW_M tires the elderly and anyone carrying bags
CLIMB_WINDOW_M = 1000   # ...within 1 km: the same 15 m spread over 5 km is a gentle rise nobody notices
MATCH_M = 8             # a sample belongs to an OSM way within 8 m (same OSM source, coordinates rounded to ~1 m)
ALIGN_COS = 0.7         # ...and only if the way runs along the route (within 45 deg), so a crossing street does not count
UNPAVED_INFO_M = 50     # 50 m of gravel or dirt is worth a line: a stretcher team or a courier bike feels it
UNPAVED_WARN = 0.20     # a fifth of the route unpaved: slow and muddy for a crowd after rain
FOREST_WARN_M = 100     # 100 m through woodland: no lighting, fallen branches after storms, people get lost
FOREST_NEAR_M = 15      # a road with woodland within 15 m counts: OSM forest polygons stop at the road edge
LOW_INFO_M = 50         # 50 m on low ground near the river is worth a line
LOW_WARN = 0.25         # a quarter of the route on low ground: the route itself may be cut when the water rises
UNLIT_INFO, UNLIT_WARN = 0.10, 0.30  # share mapped lit=no: slower and easier to lose people at night
LIT_UNKNOWN = 0.50      # lighting not mapped on half the route: say so rather than imply it is lit
MAJOR_INFO = 0.30       # 30 % along arterials: traffic and crossings, keep groups on the pavement
NO_SIDEWALK_M = 100     # 100 m of arterial mapped sidewalk=no: people walk in the traffic lane
ICE_C = 0.0             # at or below 0 degC wet ground freezes
NEAR_ICE_C, DAMP_RH = 3.0, 90  # up to 3 degC with RH >= 90 % or rain: black ice forms on cold surfaces at night

UNPAVED = {"unpaved", "gravel", "fine_gravel", "dirt", "ground", "earth", "mud", "sand", "grass", "compacted",
           "pebblestone", "rock", "woodchips", "grass_paver"}
MAJOR = {"motorway", "trunk", "primary", "secondary", "motorway_link", "trunk_link", "primary_link", "secondary_link"}
FOREST = {"forest", "wood"}
LEVELS = {"danger": 0, "warn": 1, "info": 2}
ORDER = ("steps", "steep", "ice", "climb", "low_ground", "underpass", "unpaved", "wet", "forest", "no_sidewalk",
         "unlit", "lit_unknown", "major_road", "bridge")  # within a level: ground first, then surface, then traffic

_M_LAT = 110574.0
LAT0 = 45.435  # projection reference (Galati): road and route metres must share it


def _xy(lon, lat):
    """Local metres (equirectangular about LAT0): good to well under 1 % across the city."""
    return np.asarray(lon) * 111320.0 * math.cos(math.radians(LAT0)), np.asarray(lat) * _M_LAT


@functools.lru_cache(maxsize=4)
def _terrain(folder):
    if not folder or not os.path.exists(os.path.join(folder, "terrain.json")):
        return None
    with open(os.path.join(folder, "terrain.json"), encoding="utf-8") as fh:
        meta = json.load(fh)
    z = np.fromfile(os.path.join(folder, "elev.bin"), dtype="<i2").reshape(meta["height"], meta["width"]).astype(float)
    z[z == meta["nodata"]] = np.nan
    low = None
    lg = os.path.join(folder, "lowground.geojson")
    if os.path.exists(lg):
        with open(lg, encoding="utf-8") as fh:
            low = shapely.union_all([shape(f["geometry"]) for f in json.load(fh)["features"]])
        shapely.prepare(low)
    w, s, e, n = meta["bbox"]
    cell_x = (e - w) / meta["width"] * 111320.0 * math.cos(math.radians(LAT0))
    cell_y = (n - s) / meta["height"] * _M_LAT
    return meta, _box_mean(z / 10.0, round(GRID_SMOOTH_M / 2 / cell_y), round(GRID_SMOOTH_M / 2 / cell_x)), low


def _box_mean(z, ry, rx):
    """Mean over a (2 ry + 1) x (2 rx + 1) cell box, ignoring nodata; edges use the cells that exist."""
    s, c = np.where(np.isfinite(z), z, 0.0), np.isfinite(z).astype(float)
    for axis, r in ((0, ry), (1, rx)):
        k = np.ones(2 * r + 1)
        s, c = (np.apply_along_axis(np.convolve, axis, a, k, mode="same") for a in (s, c))
    return np.where(c > 0, s / np.maximum(c, 1), np.nan)


@functools.lru_cache(maxsize=4)
def _roads(path):
    if not path or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        feats = json.load(fh)["features"]
    lines = [shapely.linestrings(np.column_stack(_xy(*np.asarray(f["geometry"]["coordinates"]).T))) for f in feats]
    keep = [i for i, ln in enumerate(lines) if ln.length > 0]  # a way with all its nodes on one spot has no direction
    return (shapely.STRtree([lines[i] for i in keep]), np.asarray([lines[i] for i in keep], dtype=object),
            [feats[i]["properties"] for i in keep], [feats[i].get("id") for i in keep])


@functools.lru_cache(maxsize=4)
def _forest(path):
    if not path or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        feats = json.load(fh)["features"]
    geom = shapely.union_all([shapely.make_valid(shape(f["geometry"])) for f in feats
                              if (f.get("properties") or {}).get("kind") in FOREST and f.get("geometry")])
    geom = shapely.transform(geom, lambda c: np.column_stack(_xy(c[:, 0], c[:, 1]))).buffer(FOREST_NEAR_M)
    shapely.prepare(geom)  # in local metres
    return geom


def _bilinear(meta, z, lon, lat):
    w, s, e, n = meta["bbox"]
    h, wd = z.shape
    fc = np.clip((lon - w) / (e - w) * wd - 0.5, 0, wd - 1)
    fr = np.clip((n - lat) / (n - s) * h - 0.5, 0, h - 1)
    c0, r0 = np.minimum(fc.astype(int), wd - 2), np.minimum(fr.astype(int), h - 2)
    tc, tr = fc - c0, fr - r0
    top = z[r0, c0] * (1 - tc) + z[r0, c0 + 1] * tc
    bot = z[r0 + 1, c0] * (1 - tc) + z[r0 + 1, c0 + 1] * tc
    out = top * (1 - tr) + bot * tr
    inside = (lon >= w) & (lon <= e) & (lat >= s) & (lat <= n)
    return np.where(inside, out, np.nan)


def _runs(ids):
    """How many separate stretches of the route each carry a non-None id (one flight of steps, one bridge)."""
    return sum(1 for i, v in enumerate(ids) if v is not None and (i == 0 or ids[i - 1] != v))


def _elevation(zs, d, step):
    """climb_m, descent_m, max_grade, steep mask, biggest single rise (m, over m) of a smoothed profile."""
    n = len(zs)
    h = max(1, int(round(GRADE_M / 2 / step))) if step else 1
    lo, hi = np.maximum(np.arange(n) - h, 0), np.minimum(np.arange(n) + h, n - 1)
    run = d[hi] - d[lo]
    grade = np.where(run > 0, (zs[hi] - zs[lo]) / np.where(run > 0, run, 1), 0.0)
    climb = descent = 0.0
    ref = zs[0]
    for v in zs[1:]:
        if v - ref >= HYST_M:
            climb, ref = climb + v - ref, v
        elif ref - v >= HYST_M:
            descent, ref = descent + ref - v, v
    w = max(1, int(round(CLIMB_WINDOW_M / step))) if step else 1  # largest gain within CLIMB_WINDOW_M of a start
    ahead = np.lib.stride_tricks.sliding_window_view(np.pad(zs, (0, w), mode="edge"), w + 1)[:n]
    j = ahead.argmax(axis=1)
    gain = ahead[np.arange(n), j] - zs
    i = int(gain.argmax())
    return climb, descent, float(np.max(np.abs(grade))), np.abs(grade) > STEEP_GRADE, (float(gain[i]), float(j[i] * step))


def _flag(code, level, text, source):
    return {"code": code, "text": text, "level": level, "source": source}


def _fmt_m(m):
    m = round(float(m), -1)
    return f"{m / 1000:.1f} km" if m >= 1000 else f"{m:.0f} m"


def profile(coords, *, terrain=TERRAIN, roads=ROADS, landcover=LANDCOVER, weather=None):
    """Profile of a walking route: see the module docstring for the contract. Pass a layer as None to switch it off."""
    pts = np.asarray(coords, dtype=float)
    if pts.ndim != 2 or pts.shape[1] != 2 or len(pts) < 2 or not np.isfinite(pts).all():
        raise ValueError("a route needs at least two finite [lon, lat] points")
    x, y = _xy(pts[:, 0], pts[:, 1])
    seg = np.hypot(np.diff(x), np.diff(y))
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    length = float(cum[-1])
    n = max(1, int(math.ceil(length / SAMPLE_M)))
    step = length / n
    d = (np.arange(n) + 0.5) * step  # one sample in the middle of each piece of `step` metres
    lon, lat = np.interp(d, cum, pts[:, 0]), np.interp(d, cum, pts[:, 1])
    k = np.clip(np.searchsorted(cum, d, side="right") - 1, 0, len(seg) - 1)
    tx, ty = np.diff(x)[k] / np.where(seg[k] > 0, seg[k], 1), np.diff(y)[k] / np.where(seg[k] > 0, seg[k], 1)
    total = length or 1.0
    share = lambda mask: round(float(np.count_nonzero(mask)) * step / total, 3)  # noqa: E731
    out = {"length_m": round(length), "climb_m": None, "descent_m": None, "max_grade": None, "steep_m": None,
           "share_unpaved": None, "steps": None, "share_forest": None, "share_low_ground": None, "share_unlit": None,
           "share_major_road": None, "coverage": {"roads": None, "surface": None, "lit": None}, "missing": [], "flags": []}
    flags = out["flags"]
    structure = np.zeros(n, dtype=bool)  # on a bridge or in a tunnel: the DEM there is the valley floor or the roof

    r = _roads(roads)
    if r is not None:
        tree, lines, props, ids = r
        spts = shapely.points(*_xy(lon, lat))
        qi, ti = tree.query_nearest(spts, max_distance=MATCH_M, all_matches=False)
        way = np.full(n, -1)
        if len(qi):
            ml = lines[ti]
            with np.errstate(invalid="ignore"):  # GEOS raises a spurious flag on repeated vertices; results are finite
                at = shapely.line_locate_point(ml, spts[qi])
            a, b = shapely.line_interpolate_point(ml, np.maximum(at - 1.0, 0)), shapely.line_interpolate_point(ml, at + 1.0)
            vx, vy = shapely.get_x(b) - shapely.get_x(a), shapely.get_y(b) - shapely.get_y(a)
            along = np.abs(vx * tx[qi] + vy * ty[qi]) / np.maximum(np.hypot(vx, vy), 1e-9) >= ALIGN_COS
            way[qi[along]] = ti[along]
        tag = lambda key: [props[w].get(key) if w >= 0 else None for w in way]  # noqa: E731
        hw, surf, lit, bridge, tunnel = tag("highway"), tag("surface"), tag("lit"), tag("bridge"), tag("tunnel")
        track = [h == "track" and tt not in (None, "grade1") for h, tt in zip(hw, tag("tracktype"))]
        unpaved = np.array([s in UNPAVED or (s is None and tr) for s, tr in zip(surf, track)])
        major = np.array([h in MAJOR for h in hw])
        structure = np.array([b not in (None, "no") or t == "yes" for b, t in zip(bridge, tunnel)])
        out["coverage"] = {"roads": share(way >= 0),
                           "surface": share([s is not None or tr for s, tr in zip(surf, track)]),
                           "lit": share([v is not None for v in lit])}
        out.update(share_unpaved=share(unpaved), share_unlit=share([v == "no" for v in lit]), share_major_road=share(major))
        run_of = lambda mask: _runs([ids[w] if m else None for w, m in zip(way, mask)])  # noqa: E731
        out["steps"] = run_of([h == "steps" for h in hw])
        if out["steps"]:
            many = "flight" if out["steps"] == 1 else "flights"
            flags.append(_flag("steps", "danger", f"{out['steps']} {many} of steps: no stretchers or wheelchairs", SRC_OSM))
        unpaved_m = np.count_nonzero(unpaved) * step
        if unpaved_m >= UNPAVED_INFO_M:
            kinds = sorted({s or "track" for s, u in zip(surf, unpaved) if u})
            level = "warn" if out["share_unpaved"] >= UNPAVED_WARN else "info"
            flags.append(_flag("unpaved", level, f"Unpaved {_fmt_m(unpaved_m)} ({out['share_unpaved']:.0%}, "
                               f"{', '.join(kinds[:3])}): slippery when wet", SRC_OSM))
        if out["share_unlit"] >= UNLIT_INFO:
            level = "warn" if out["share_unlit"] >= UNLIT_WARN else "info"
            flags.append(_flag("unlit", level, f"Unlit {out['share_unlit']:.0%}: slow at night", SRC_OSM))
        unknown_lit = 1 - out["coverage"]["lit"]
        if unknown_lit >= LIT_UNKNOWN:
            flags.append(_flag("lit_unknown", "info", f"Street lighting not mapped on {unknown_lit:.0%}: "
                               "check before a night move", SRC_OSM))
        no_sw = np.count_nonzero(major & np.array([v in ("no", "none") for v in tag("sidewalk")])) * step
        if no_sw >= NO_SIDEWALK_M:
            flags.append(_flag("no_sidewalk", "warn", f"No pavement along a main road {_fmt_m(no_sw)}: "
                               "people walk in the traffic lane", SRC_OSM))
        if out["share_major_road"] >= MAJOR_INFO:
            flags.append(_flag("major_road", "info", f"Along main roads {out['share_major_road']:.0%}: traffic and "
                               "crossings, keep groups on the pavement", SRC_OSM))
        under = run_of([t == "yes" for t in tunnel])
        if under:
            flags.append(_flag("underpass", "warn", f"{under} underpass{'es' if under > 1 else ''}: floods first, "
                               "check before sending people", SRC_OSM))
        bridges = run_of([b not in (None, "no") for b in bridge])
        if bridges:
            flags.append(_flag("bridge", "info", f"{bridges} bridge{'s' if bridges > 1 else ''}: check after a flood "
                               "or an earthquake", SRC_OSM))
    else:
        out["missing"].append("roads")

    t = _terrain(terrain)
    zs = None
    if t is not None:
        meta, grid, low = t
        z = _bilinear(meta, grid, lon, lat)
        ok = np.isfinite(z) & ~structure
        if ok.any():
            z = np.interp(d, d[ok], z[ok])  # across bridges, tunnels and nodata: straight between the ends
            win = max(1, int(round(SMOOTH_M / step)) | 1) if step else 1
            zs = np.convolve(np.pad(z, win // 2, mode="edge"), np.ones(win) / win, mode="valid")
    if zs is not None:
        climb, descent, gmax, steep, (rise, over) = _elevation(zs, d, step)
        out.update(climb_m=round(climb), descent_m=round(descent), max_grade=round(gmax, 3),
                   steep_m=round(float(np.count_nonzero(steep)) * step))
        if rise >= CLIMB_WARN_M:
            flags.append(_flag("climb", "warn", f"Long climb: +{rise:.0f} m over {_fmt_m(over)}", SRC_DEM))
        if out["steep_m"] >= STEEP_WARN_M:
            level = "danger" if gmax >= DANGER_GRADE else "warn"
            flags.append(_flag("steep", level, f"Steep {_fmt_m(out['steep_m'])} (up to {gmax:.0%}): "
                               "hard with stretchers and wheelchairs", SRC_DEM))
        if low is not None:
            on_low = shapely.contains_xy(low, lon, lat) & ~structure  # a bridge deck stays above the water
            out["share_low_ground"] = share(on_low)
            low_m = np.count_nonzero(on_low) * step
            if low_m >= LOW_INFO_M:
                level = "warn" if out["share_low_ground"] >= LOW_WARN else "info"
                flags.append(_flag("low_ground", level, f"Crosses low ground {_fmt_m(low_m)} ({out['share_low_ground']:.0%}, "
                                   f"under {meta['low_m']:g} m above the Danube): floods first",
                                   f"ESTIMATED (GLO-30, under {meta['low_m']:g} m above an assumed river level of "
                                   f"{meta['river_m']:g} m)"))
        else:
            out["missing"].append("lowground")
    else:
        out["missing"].append("terrain")

    f = _forest(landcover)
    if f is not None:
        in_forest = shapely.contains_xy(f, *_xy(lon, lat))
        out["share_forest"] = share(in_forest)
        forest_m = np.count_nonzero(in_forest) * step
        if forest_m >= FOREST_WARN_M:
            flags.append(_flag("forest", "warn", f"Through or along woodland {_fmt_m(forest_m)}: no lighting, fallen branches "
                               "after storms", SRC_OSM))
    else:
        out["missing"].append("landcover")

    if weather:
        flags.extend(_weather_flags(weather, out))
    flags.sort(key=lambda fl: (LEVELS[fl["level"]], ORDER.index(fl["code"])))
    return out


def _weather_flags(w, out):
    """Ice and wet-surface flags from caller-supplied weather. The caller labels its source (default SCENARIO)."""
    src, t_c, rh, rain = w.get("source", "SCENARIO"), w.get("t_c"), w.get("rh"), w.get("rain")
    hard = [name for name, on in (("steps", out["steps"]), ("steep stretch", (out["steep_m"] or 0) >= STEEP_WARN_M),
                                  ("unpaved stretch", (out["share_unpaved"] or 0) >= UNPAVED_WARN)) if on]
    worst = f", worst on the {' and '.join(hard)}" if hard else ""
    if t_c is not None and t_c <= ICE_C:
        return [_flag("ice", "danger" if hard else "warn", f"Freezing ({t_c:g} degC): icy surfaces likely{worst}", src)]
    if t_c is not None and t_c <= NEAR_ICE_C and ((rh is not None and rh >= DAMP_RH) or rain):
        return [_flag("ice", "warn", f"Near freezing ({t_c:g} degC) and damp: black ice possible after dark{worst}", src)]
    if rain and hard:
        return [_flag("wet", "warn", f"Rain: slippery on the {' and '.join(hard)}", src)]
    return []


