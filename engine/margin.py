"""ALGO-1: exponential-kernel Hawkes hazard rate and 1D Kalman holdover for shelter time margins.

All kernel and process-noise parameters are explicitly labelled SCENARIO (not fitted to
historical strike data). Output preserves the IFACE-3 (margin_h_low, margin_h_high)
contract while replacing fixed-multiplier shortcuts with a principled time-margin model:

  1. Hawkes self-exciting intensity (events / hour):
         lambda(t) = mu_p + sum_{t_i <= t} alpha_{type(i)} * exp(-beta * (t - t_i)) * exp(-d_i / R_km)
     where mu_p is calibrated to the place's baseline mean margin T_0 = (lo_0 + hi_0) / 2.
     Expected time-to-hazard scales as T_hazard(t) = T_0 * (mu_p / lambda(t)).

  2. 1D Kalman random-walk holdover during sensor silence / GNSS jamming, on the relative error
     r = sigma / T_hazard, so the band scales with the horizon Hawkes predicts:
         P(dt) = r_0^2 + q * dt_h,  r_0 = sigma_0 / T_0
         sigma(dt) = T_hazard * min(r_max, sqrt(P(dt)))
     When a node is LIVE (age <= STALE_S), measurement updates keep the variance at r_0^2.
     When a node is STALE or ESTIMATED, variance grows linearly with silence dt_h,
     shrinking margin_h_low = max(0, T_hazard - 2*sigma) and widening
     margin_h_high = T_hazard + 2*sigma. A healthy shelter keeps low > 0; only long silence
     (r reaching r_max = 0.5) takes it to 0.
"""

import math
from datetime import datetime, timezone


# SCENARIO parameters (labelled explicitly; not calibrated on historical war data)
SCENARIO_PARAMS = {
    "beta_per_h": 0.693,        # exponential decay rate (~1.0 h half-life)
    "spatial_scale_km": 1.5,    # spatial attenuation scale for nearby events
    "kalman_q_rel2_per_h": 0.08,  # holdover growth of the relative variance (r^2) per hour of silence
    "max_rel_sigma": 0.5,         # r cap: low reaches 0 only after long silence (~2.8 h for a 4-8 h place)
    "estimated_silence_h": 0.5, # assumed silence for unsensed (ESTIMATED) places
    "degraded_factor": 0.5,     # margin multiplier when internal shelter env is degraded
    "alpha_by_type": {
        "gnss_interference": 0.35,
        "road_blocked": 0.20,
        "hazard_event": 0.45,
        "shelter_env_warn": 0.15,
        "shelter_env_alarm": 0.40,
    },
}

MODEL_LABEL = "hawkes-kalman (SCENARIO)"


def _parse_ts(value):
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _dist_km(a, b):
    lat = math.radians(0.5 * (a["lat"] + b["lat"]))
    dx = (a["lon"] - b["lon"]) * 111.32 * math.cos(lat)
    dy = (a["lat"] - b["lat"]) * 110.57
    return math.hypot(dx, dy)


def _event_excitation_key(event):
    """Map an authenticated IFACE-2 event to a Hawkes excitation key, or None if benign."""
    etype = event.get("type")
    if etype in ("gnss_interference", "road_blocked", "hazard_event"):
        return etype
    if etype == "shelter_env":
        if event.get("gas_alarm") or event.get("smoke") or event.get("water") or (
            event.get("co_ppm") is not None and event["co_ppm"] >= 50
        ):
            return "shelter_env_alarm"
        if event.get("gas") or (event.get("co_ppm") is not None and event["co_ppm"] >= 30) or (
            event.get("co2_ppm") is not None and event["co2_ppm"] >= 1500
        ) or event.get("power") == "lost":
            return "shelter_env_warn"
    return None


def _resolved_node(event, binds):
    """Apply registry node_id -> place bindings identically to engine.node_states."""
    target = event.get("node")
    if binds:
        nid = event.get("node_id")
        if nid is not None:
            if nid in binds:
                return binds[nid]
            if str(nid) in binds:
                return binds[str(nid)]
    return target


def hawkes_intensity(place, events, now, place_coords=None, binds=None, params=SCENARIO_PARAMS):
    """Compute exponential-kernel Hawkes intensity lambda(t) (events/hour) at a place."""
    lo0, hi0 = place["margin_h"]
    t0_h = max(0.25, 0.5 * (lo0 + hi0))
    mu = 1.0 / t0_h
    if not events or now is None:
        return mu, mu

    now_dt = _parse_ts(now)
    beta = params["beta_per_h"]
    r_km = params["spatial_scale_km"]
    alphas = params["alpha_by_type"]
    place_coords = place_coords or {}

    excitation = 0.0
    for ev in events:
        if ev.get("auth") not in ("ok", "gateway"):
            continue
        key = _event_excitation_key(ev)
        if not key or "rx_ts" not in ev:
            continue
        dt_h = (now_dt - _parse_ts(ev["rx_ts"])).total_seconds() / 3600.0
        if dt_h < 0.0:
            continue
        resolved = _resolved_node(ev, binds)
        # Spatial weight: exact bound place match -> 1.0, otherwise exponential decay with distance
        if resolved == place["id"]:
            w_space = 1.0
        elif ev.get("lon") is not None and ev.get("lat") is not None:
            w_space = math.exp(-_dist_km(place, {"lon": ev["lon"], "lat": ev["lat"]}) / r_km)
        elif resolved in place_coords:
            w_space = math.exp(-_dist_km(place, place_coords[resolved]) / r_km)
        else:
            w_space = 0.25  # sector-wide / unlocated event fallback (SCENARIO)
        excitation += alphas[key] * math.exp(-beta * dt_h) * w_space

    return mu, mu + excitation


def compute_margin(place, node_state, events=(), now=None, place_coords=None, binds=None, params=SCENARIO_PARAMS):
    """Compute (margin_h_low, margin_h_high, hazard_rate_h, sigma_h) using Hawkes + Kalman holdover.

    Preserves exact baseline (lo0, hi0) when status='ok', fresh='LIVE', and no exciting events exist.
    """
    lo0, hi0 = float(place["margin_h"][0]), float(place["margin_h"][1])
    t0_h = 0.5 * (lo0 + hi0)
    sigma0 = max(0.0, 0.25 * (hi0 - lo0))  # so t0 +/- 2*sigma0 == [lo0, hi0]
    r0 = sigma0 / t0_h if t0_h > 0 else 0.0

    status = node_state["status"] if node_state else "ok"
    fresh = node_state["fresh"] if node_state else "ESTIMATED"
    age_s = node_state.get("age_s") if node_state else None

    mu, lam = hawkes_intensity(place, events, now, place_coords=place_coords, binds=binds, params=params)
    if status == "unusable":
        return 0.0, 0.0, round(lam, 4), 0.0

    # Hawkes scaling: higher intensity shrinks expected usable horizon
    t_hazard = t0_h * (mu / lam) if lam > 0 else t0_h
    if status == "degraded":
        t_hazard *= params["degraded_factor"]  # sigma scales with it through r

    # 1D Kalman prediction step: relative variance grows linearly during sensor silence
    if fresh == "STALE":
        dt_h = max(0.0, (age_s if age_s is not None else 90.0) / 3600.0)
    elif fresh == "ESTIMATED":
        dt_h = params["estimated_silence_h"]  # no live sensor attached: the scenario silence assumption
    else:
        dt_h = 0.0
    r = min(params["max_rel_sigma"], math.sqrt(r0 * r0 + params["kalman_q_rel2_per_h"] * dt_h))
    sigma = t_hazard * r

    lo = max(0.0, t_hazard - 2.0 * sigma)
    hi = max(lo, t_hazard + 2.0 * sigma)
    return round(lo, 2), round(hi, 2), round(lam, 4), round(sigma, 3)
