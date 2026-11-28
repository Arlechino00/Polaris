"""Tests for ALGO-1 Hawkes hazard rate + 1D Kalman holdover in engine/margin.py."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from margin import MODEL_LABEL, compute_margin, hawkes_intensity  # noqa: E402


PLACE = {"id": "S1", "lon": 28.04, "lat": 45.435, "margin_h": [4.0, 8.0]}
LIVE = {"status": "ok", "fresh": "LIVE", "age_s": 0.0}
NOW = "2026-11-29T10:30:00Z"


def test_baseline_exact():
    lo, hi, rate, sigma = compute_margin(PLACE, LIVE, events=[], now=NOW)
    assert (lo, hi) == (4.0, 8.0), (lo, hi)
    assert abs(rate - 1.0 / 6.0) < 1e-3, rate
    assert abs(sigma - 1.0) < 1e-3, sigma


def test_hawkes_excitation_and_decay():
    recent_jam = {"node": "S1", "type": "gnss_interference", "auth": "ok", "rx_ts": "2026-11-29T10:25:00Z"}
    old_jam = {"node": "S1", "type": "gnss_interference", "auth": "ok", "rx_ts": "2026-11-29T07:30:00Z"}
    _, lam_base = hawkes_intensity(PLACE, [], NOW)
    _, lam_recent = hawkes_intensity(PLACE, [recent_jam], NOW)
    _, lam_old = hawkes_intensity(PLACE, [old_jam], NOW)
    _, lam_cluster = hawkes_intensity(PLACE, [recent_jam, recent_jam], NOW)
    assert lam_base < lam_old < lam_recent < lam_cluster, (lam_base, lam_old, lam_recent, lam_cluster)

    lo_base, hi_base, _, _ = compute_margin(PLACE, LIVE, events=[], now=NOW)
    lo_recent, hi_recent, _, _ = compute_margin(PLACE, LIVE, events=[recent_jam], now=NOW)
    assert lo_recent < lo_base and hi_recent < hi_base, (lo_base, lo_recent, hi_base, hi_recent)


def test_spatial_attenuation():
    near = {"node": "N-near", "type": "hazard_event", "auth": "ok", "rx_ts": "2026-11-29T10:28:00Z",
            "lon": 28.041, "lat": 45.435}
    far = {"node": "N-far", "type": "hazard_event", "auth": "ok", "rx_ts": "2026-11-29T10:28:00Z",
           "lon": 28.100, "lat": 45.480}
    _, lam_near = hawkes_intensity(PLACE, [near], NOW)
    _, lam_far = hawkes_intensity(PLACE, [far], NOW)
    assert lam_near > lam_far, (lam_near, lam_far)


def test_kalman_holdover_grows_with_silence():
    stale_5m = {"status": "ok", "fresh": "STALE", "age_s": 300.0}
    stale_30m = {"status": "ok", "fresh": "STALE", "age_s": 1800.0}
    lo0, hi0, _, sig0 = compute_margin(PLACE, LIVE, events=[], now=NOW)
    lo5, hi5, _, sig5 = compute_margin(PLACE, stale_5m, events=[], now=NOW)
    lo30, hi30, _, sig30 = compute_margin(PLACE, stale_30m, events=[], now=NOW)
    assert sig0 < sig5 < sig30, (sig0, sig5, sig30)
    assert lo30 < lo5 < lo0, (lo30, lo5, lo0)
    assert hi0 < hi5 < hi30, (hi0, hi5, hi30)


def test_unusable_clamps_to_zero():
    unusable = {"status": "unusable", "fresh": "LIVE", "age_s": 0.0}
    lo, hi, _, sig = compute_margin(PLACE, unusable, events=[], now=NOW)
    assert (lo, hi, sig) == (0.0, 0.0, 0.0), (lo, hi, sig)
    assert "SCENARIO" in MODEL_LABEL


def test_registry_bindings_route_hawkes_excitation():
    p1 = {"id": "P-0001", "lon": 28.070, "lat": 45.450, "margin_h": [4.0, 8.0]}
    coords = {"S1": {"lon": PLACE["lon"], "lat": PLACE["lat"]}, "P-0001": {"lon": p1["lon"], "lat": p1["lat"]}}
    ev = {"node": "S1", "node_id": 7, "type": "gnss_interference", "auth": "ok", "rx_ts": "2026-11-29T10:29:00Z"}
    binds = {7: "P-0001"}
    _, lam_s1 = hawkes_intensity(PLACE, [ev], NOW, place_coords=coords, binds=binds)
    _, lam_p1 = hawkes_intensity(p1, [ev], NOW, place_coords=coords, binds=binds)
    assert lam_p1 > lam_s1, (lam_p1, lam_s1)


def test_estimated_widens_uncertainty():
    lo_live, hi_live, _, sig_live = compute_margin(PLACE, LIVE, events=[], now=NOW)
    lo_est, hi_est, _, sig_est = compute_margin(PLACE, None, events=[], now=NOW)
    assert sig_est > sig_live, (sig_est, sig_live)
    assert lo_est < lo_live and hi_est > hi_live, (lo_est, lo_live, hi_est, hi_live)


def test_healthy_shelter_keeps_a_lower_margin():
    # #51 review: an ok, non-STALE shelter must not read "may already be unusable", even right after nearby jamming
    jam = {"node": "S1", "type": "gnss_interference", "auth": "ok", "rx_ts": "2026-11-29T10:25:00Z"}
    for state in (LIVE, None):  # None = ESTIMATED (no sensor attached)
        lo, hi, _, _ = compute_margin(PLACE, state, events=[jam, jam], now=NOW)
        assert lo > 0.4 * (lo + hi) / 2, (state, lo, hi)


if __name__ == "__main__":
    test_baseline_exact()
    test_hawkes_excitation_and_decay()
    test_spatial_attenuation()
    test_kalman_holdover_grows_with_silence()
    test_unusable_clamps_to_zero()
    test_registry_bindings_route_hawkes_excitation()
    test_estimated_widens_uncertainty()
    test_healthy_shelter_keeps_a_lower_margin()
    print("ALGO-1 Hawkes + Kalman holdover tests passed (8 cases)")
