"""Tests for engine/route_profile.py on real Galati routes (walk graph on the OSM basemap, simplified to 1 m).

Terrain is the committed GLO-30 grid, roads the committed road_attrs.geojson. Land cover is a polygon written per test,
so the tests do not depend on the shared landcover.geojson being there.
"""

import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import route_profile as rp  # noqa: E402

# From the riverside district (8 m) up the Danube bluff to the plateau (56 m), Str. Portului side.
BLUFF = [[28.06199, 45.43683], [28.06143, 45.43677], [28.06143, 45.43591], [28.06148, 45.43584], [28.06031, 45.43556],
         [28.06031, 45.43513], [28.06002, 45.43515], [28.05985, 45.4352], [28.05959, 45.43533], [28.05917, 45.43557],
         [28.05887, 45.43576], [28.05857, 45.43537], [28.0584, 45.43528], [28.05807, 45.43507], [28.05783, 45.43488],
         [28.05643, 45.43486], [28.05551, 45.43491], [28.05488, 45.43498], [28.05462, 45.43494], [28.05443, 45.43488],
         [28.05431, 45.43482], [28.0541, 45.4347], [28.05391, 45.43455], [28.05379, 45.43451], [28.05292, 45.43436],
         [28.05269, 45.43434], [28.05276, 45.43414], [28.05285, 45.43372], [28.05225, 45.4335], [28.05104, 45.43311],
         [28.05072, 45.43361], [28.05043, 45.43414], [28.05036, 45.43424], [28.04926, 45.43411], [28.04908, 45.43411],
         [28.04845, 45.43417], [28.04754, 45.43423], [28.04677, 45.43443], [28.04448, 45.43511], [28.04298, 45.43566],
         [28.03651, 45.43645], [28.03538, 45.43648], [28.03536, 45.4367]]
# Flat street along the Lake Brates shore, all of it on low ground.
LOW = [[28.07718, 45.45301], [28.078, 45.45286], [28.07828, 45.45283], [28.07837, 45.45284], [28.07854, 45.45283],
       [28.07905, 45.45273], [28.07984, 45.45261], [28.08218, 45.4523], [28.08274, 45.45226], [28.09034, 45.45122],
       [28.0911, 45.45114], [28.09854, 45.45016], [28.09861, 45.45017], [28.09866, 45.4502], [28.09879, 45.45058],
       [28.09885, 45.45063], [28.09899, 45.45064], [28.09907, 45.45061], [28.09917, 45.4506]]
# West side, over the 1.2 km viaduct across the Tiglina valley: the DEM under it drops 44 m, the deck does not.
VIADUCT = [[27.9869, 45.44096], [27.98748, 45.44093], [27.9887, 45.4409], [27.98906, 45.44087], [27.98911, 45.44088],
           [27.98919, 45.44093], [27.98921, 45.441], [27.98951, 45.441], [27.99248, 45.4409], [28.0063, 45.44057],
           [28.00833, 45.44055], [28.0088, 45.44053], [28.00872, 45.44016], [28.00864, 45.44001], [28.00857, 45.43994],
           [28.00846, 45.43987], [28.00825, 45.43977], [28.00804, 45.43969], [28.00766, 45.43962], [28.00746, 45.43961],
           [28.0073, 45.4374], [28.00712, 45.43522], [28.00702, 45.43355], [28.00696, 45.43316], [28.00688, 45.43287],
           [28.00625, 45.43125], [28.00611, 45.43085], [28.00603, 45.43046], [28.00577, 45.42869], [28.00558, 45.42768],
           [28.00538, 45.42642], [28.00528, 45.42618], [28.00524, 45.42616], [28.00521, 45.42612], [28.00522, 45.42605],
           [28.00524, 45.42602], [28.00525, 45.42576], [28.00517, 45.42534]]
# OSM way 91591982: 123 concrete steps, lit=no. Not on the basemap graph, so taken as its own route.
STEPS = [[28.03469, 45.41893], [28.03535, 45.41827]]
# OSM way 847230616: unclassified, surface=gravel, tracktype=grade2 (first 1 km), near Lake Brates.
GRAVEL = [[28.11169, 45.44917], [28.11169, 45.44924], [28.11167, 45.44927], [28.11164, 45.4493], [28.11159, 45.44931],
          [28.11149, 45.44932], [28.11046, 45.44924], [28.11013, 45.44924], [28.10929, 45.44937], [28.10697, 45.44963],
          [28.10531, 45.44987], [28.10333, 45.45008], [28.10259, 45.45019], [28.09907, 45.45061], [28.09899, 45.45064],
          [28.09885, 45.45063]]

KEYS = {"length_m", "climb_m", "descent_m", "max_grade", "steep_m", "share_unpaved", "steps", "share_forest",
        "share_low_ground", "share_unlit", "share_major_road", "coverage", "missing", "flags"}


def codes(p):
    return [f["code"] for f in p["flags"]]


def flag(p, code):
    return next(f for f in p["flags"] if f["code"] == code)


@pytest.fixture
def no_landcover(tmp_path):
    return str(tmp_path / "landcover.geojson")  # never written: the layer is off


def test_bluff_climb_is_real(no_landcover):
    p = rp.profile(BLUFF, landcover=no_landcover)
    assert set(p) == KEYS
    assert 2400 < p["length_m"] < 2700
    assert 35 <= p["climb_m"] <= 60 and p["descent_m"] <= 5, p
    assert 0.08 < p["max_grade"] < 0.2 and p["steep_m"] >= rp.STEEP_WARN_M
    climb = flag(p, "climb")
    assert climb["level"] == "warn" and climb["source"] == "REAL DATA (GLO-30)" and climb["text"].startswith("Long climb: +")
    assert flag(p, "steep")["level"] == "warn"


def test_reverse_route_swaps_climb_and_descent(no_landcover):
    up, down = rp.profile(BLUFF, landcover=no_landcover), rp.profile(BLUFF[::-1], landcover=no_landcover)
    assert abs(up["climb_m"] - down["descent_m"]) <= 3 and "climb" not in codes(down)


def test_flat_low_ground_street(no_landcover):
    p = rp.profile(LOW, landcover=no_landcover)
    assert p["climb_m"] <= 3 and p["descent_m"] <= 3 and p["steep_m"] == 0, p
    assert "climb" not in codes(p) and "steep" not in codes(p)
    assert p["share_low_ground"] > 0.9
    low = flag(p, "low_ground")
    assert low["level"] == "warn" and low["source"].startswith("ESTIMATED") and "floods first" in low["text"]


def test_viaduct_is_not_read_as_a_valley(no_landcover):
    on_deck = rp.profile(VIADUCT, landcover=no_landcover)
    assert on_deck["steep_m"] == 0 and on_deck["max_grade"] < rp.STEEP_GRADE, on_deck
    assert "bridge" in codes(on_deck)
    blind = rp.profile(VIADUCT, roads=None, landcover=no_landcover)  # no OSM bridge tags: the valley floor shows
    assert blind["steep_m"] > rp.STEEP_WARN_M and blind["max_grade"] > 0.15


def test_steps_flight(no_landcover):
    p = rp.profile(STEPS, landcover=no_landcover)
    assert p["steps"] == 1 and p["flags"][0]["code"] == "steps" and p["flags"][0]["level"] == "danger"
    assert "no stretchers or wheelchairs" in p["flags"][0]["text"] and p["flags"][0]["source"] == "REAL DATA (OSM)"
    assert p["share_unlit"] == 1.0 and flag(p, "unlit")["level"] == "warn"


def test_unpaved_gravel(no_landcover):
    p = rp.profile(GRAVEL, landcover=no_landcover)
    assert p["share_unpaved"] > 0.9 and p["coverage"]["surface"] > 0.9
    f = flag(p, "unpaved")
    assert f["level"] == "warn" and "gravel" in f["text"] and "slippery when wet" in f["text"]


def test_paved_street_reads_paved(no_landcover):
    p = rp.profile(BLUFF, landcover=no_landcover)
    assert p["share_unpaved"] == 0.0 and p["coverage"]["roads"] > 0.95 and "unpaved" not in codes(p)


def test_forest_from_landcover(tmp_path):
    lon = [c[0] for c in GRAVEL]
    mid = (min(lon) + max(lon)) / 2
    box = lambda w, e, kind: {"type": "Feature", "properties": {"kind": kind},  # noqa: E731
                              "geometry": {"type": "Polygon", "coordinates": [[[w, 45.44], [e, 45.44], [e, 45.46], [w, 45.46], [w, 45.44]]]}}
    lc = tmp_path / "landcover.geojson"
    lc.write_text(json.dumps({"type": "FeatureCollection",
                              "features": [box(mid, 28.12, "forest"), box(28.09, mid, "park")]}), encoding="utf-8")
    p = rp.profile(GRAVEL, landcover=str(lc))
    assert 0.4 < p["share_forest"] < 0.6, p["share_forest"]  # the park half does not count
    assert flag(p, "forest")["level"] == "warn" and flag(p, "forest")["text"].startswith("Through or along woodland")


def test_missing_layers_degrade_to_unknown(tmp_path):
    gone = str(tmp_path / "nope")
    p = rp.profile(BLUFF, terrain=gone, roads=gone, landcover=gone)
    assert set(p) == KEYS and p["length_m"] > 2400
    assert all(p[k] is None for k in KEYS - {"length_m", "coverage", "missing", "flags"})
    assert p["missing"] == ["roads", "terrain", "landcover"] and p["flags"] == []
    only_roads_gone = rp.profile(GRAVEL, roads=None, landcover=gone)
    assert only_roads_gone["share_unpaved"] is None and only_roads_gone["steps"] is None
    assert "unpaved" not in codes(only_roads_gone) and only_roads_gone["share_low_ground"] > 0.5
    assert only_roads_gone["share_forest"] is None and "forest" not in codes(only_roads_gone)


def test_weather_is_optional_and_labelled(no_landcover):
    icy = rp.profile(BLUFF, landcover=no_landcover, weather={"t_c": -2, "rh": 80, "source": "SCENARIO"})
    ice = flag(icy, "ice")
    assert ice["level"] == "danger" and ice["source"] == "SCENARIO" and "icy surfaces likely" in ice["text"]
    assert icy["flags"][0]["code"] in ("ice", "steep")
    damp = rp.profile(LOW, landcover=no_landcover, weather={"t_c": 2, "rh": 95})
    assert flag(damp, "ice")["level"] == "warn" and "black ice" in flag(damp, "ice")["text"]
    wet = rp.profile(GRAVEL, landcover=no_landcover, weather={"t_c": 12, "rain": True, "source": "REAL DATA (station)"})
    assert flag(wet, "wet")["source"] == "REAL DATA (station)"
    mild = rp.profile(BLUFF, landcover=no_landcover, weather={"t_c": 15, "rh": 60})
    assert not {"ice", "wet"} & set(codes(mild))
    assert codes(rp.profile(BLUFF, landcover=no_landcover)) == codes(mild)


def test_output_is_json_and_wording(no_landcover):
    for route in (BLUFF, LOW, VIADUCT, STEPS, GRAVEL):
        p = rp.profile(route, landcover=no_landcover, weather={"t_c": -1})
        assert json.loads(json.dumps(p)) == p
        levels = [rp.LEVELS[f["level"]] for f in p["flags"]]
        assert levels == sorted(levels)
        for f in p["flags"]:
            assert set(f) == {"code", "text", "level", "source"} and f["source"]
            assert "safe" not in f["text"].lower()
    for path in (rp.__file__, os.path.join(rp.ROOT, "ui", "tools", "build_road_attrs.py")):
        with open(path, encoding="utf-8") as fh:
            assert "safe" not in fh.read().lower(), path


def test_rejects_a_route_without_two_points():
    with pytest.raises(ValueError):
        rp.profile([[28.05, 45.43]])
    with pytest.raises(ValueError):
        rp.profile([[28.05, 45.43], [float("nan"), 45.43]])
