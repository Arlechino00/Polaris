// Location checks for shelters, medical posts and nodes ("is this pin in a weird place?").
// Transparent rules, never a learned score: each finding names its value, its limit and its source.
// Severity: BLOCK (no new arrivals until the officer overrides with a reason), WARN, NOTE.
// Thresholds come from the expert debate (docs in the PR); all are UNVERIFIED until ISU tunes them.

export const AREA = [27.96, 45.39, 28.12, 45.48] // W, S, E, N: the mapped Galați area (basemap, terrain, imagery)
const LIMITS = {
  cordonNear: 300, // m: shelters get a NOTE, medical posts a WARN
  roadShelter: 150, // m to the nearest mapped road
  roadMedical: 50, // m: ambulances must reach a medical post
  duplicate: 25, // m between two places
  nodeOffset: 50, // m between a node's own fix and its shelter
  slopeMedical: 15, // % at the pin, medical posts only (flat ground for stretchers)
}
const SEV_RANK = { BLOCK: 0, WARN: 1, NOTE: 2 }

// ---------------------------------------------------------------- geometry (metres, local equirectangular)
const K = 111320
const mx = (lon, lat0) => lon * K * Math.cos((lat0 * Math.PI) / 180)
const my = (lat) => lat * 110574
function segDist(p, a, b, lat0) {
  const [px, py, ax, ay, bx, by] = [mx(p[0], lat0), my(p[1]), mx(a[0], lat0), my(a[1]), mx(b[0], lat0), my(b[1])]
  const dx = bx - ax
  const dy = by - ay
  const t = dx || dy ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy))) : 0
  return Math.hypot(px - ax - t * dx, py - ay - t * dy)
}
export const metres = (a, b) => Math.hypot(mx(a[0] - b[0], (a[1] + b[1]) / 2), my(a[1] - b[1]))
function inRing(p, ring) {
  let hit = false
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i]
    const [xj, yj] = ring[j]
    if (yi > p[1] !== yj > p[1] && p[0] < ((xj - xi) * (p[1] - yi)) / (yj - yi) + xi) hit = !hit
  }
  return hit
}
const polys = (g) => (g.type === 'Polygon' ? [g.coordinates] : g.type === 'MultiPolygon' ? g.coordinates : [])
export const inPolygon = (p, g) => polys(g).some((rings) => inRing(p, rings[0]) && !rings.slice(1).some((h) => inRing(p, h)))
function distToLines(p, lines) {
  let best = Infinity
  for (const l of lines) for (let i = 1; i < l.length; i++) best = Math.min(best, segDist(p, l[i - 1], l[i], p[1]))
  return best
}
const edgeDist = (p, g) => distToLines(p, polys(g).flat())

// ---------------------------------------------------------------- context built once from the loaded layers
export function buildContext(basemap, terrain) {
  const water = []
  const roads = []
  for (const f of basemap?.features || []) {
    const k = f.properties?.kind
    if (k === 'water') water.push(f.geometry)
    else if (k === 'major' || k === 'minor') roads.push(f.geometry.coordinates)
  }
  return { water, roads, terrain }
}

// Slope in percent at a point from the DEM grid (central differences over one cell).
export function slopeAt(terrain, p) {
  if (!terrain?.grid) return null
  const { bbox: [w, s, e, n], width, height, grid } = terrain
  const c = Math.round(((p[0] - w) / (e - w)) * (width - 1))
  const r = Math.round(((n - p[1]) / (n - s)) * (height - 1))
  if (c < 1 || r < 1 || c >= width - 1 || r >= height - 1) return null
  const z = (cc, rr) => grid[rr * width + cc] / 10
  const dxm = ((e - w) / width) * K * Math.cos((p[1] * Math.PI) / 180)
  const dym = ((n - s) / height) * 110574
  const gx = (z(c + 1, r) - z(c - 1, r)) / (2 * dxm)
  const gy = (z(c, r + 1) - z(c, r - 1)) / (2 * dym)
  return Math.round(Math.hypot(gx, gy) * 100)
}

const out = (p) => p[0] < AREA[0] || p[0] > AREA[2] || p[1] < AREA[1] || p[1] > AREA[3]

// place: { id, kind: 'shelter'|'medical_tent'|'node', lon, lat, shelter? (for nodes), fix? [lon,lat] }
// world: { ctx, cordon (GeoJSON geometry|null), places: [{id, lon, lat}] }
export function checkPlace(place, world) {
  const p = [place.lon, place.lat]
  const medical = place.kind === 'medical_tent'
  const f = []
  if (out(p)) {
    const swapped = !out([place.lat, place.lon])
    f.push({ rule: 'L1', sev: 'BLOCK', text: `Pin outside the mapped Galați area${swapped ? ': latitude and longitude look swapped' : ''}. Check the coordinates.`, source: 'map extent' })
    return f // nothing else can be judged
  }
  if (world.ctx.water.some((g) => inPolygon(p, g))) {
    f.push({ rule: 'L2', sev: 'BLOCK', text: 'Pin is in the Danube or other open water. Check the coordinates.', source: 'OSM water · REAL DATA' })
  }
  if (world.cordon) {
    if (inPolygon(p, world.cordon)) {
      f.push({ rule: 'L3', sev: 'BLOCK', text: medical ? 'Inside the debris cordon: a medical post cannot stay here, except as a casualty collection point.' : 'Inside the debris cordon: no new arrivals.', source: 'cordon', overridable: medical ? 'ccp' : 'reason' })
    } else {
      const d = Math.round(edgeDist(p, world.cordon))
      if (d <= LIMITS.cordonNear) f.push({ rule: 'L4', sev: medical ? 'WARN' : 'NOTE', text: `${d} m from the cordon edge (within ${LIMITS.cordonNear} m).`, source: 'cordon' })
    }
  }
  if (world.ctx.roads.length && place.kind !== 'node') {
    const lim = medical ? LIMITS.roadMedical : LIMITS.roadShelter
    const d = Math.round(distToLines(p, world.ctx.roads))
    if (d > lim) f.push({ rule: 'L5', sev: 'WARN', text: `Nearest mapped road ${d} m away (limit ${lim} m). Check ${medical ? 'ambulance' : 'walking'} access.`, source: 'OSM roads · REAL DATA, footpaths not mapped' })
  }
  for (const o of world.places) {
    if (o.id === place.id) continue
    const d = metres(p, [o.lon, o.lat])
    if (d < LIMITS.duplicate) f.push({ rule: 'L6', sev: 'NOTE', text: `${Math.round(d)} m from ${o.id}: possible duplicate entry.`, source: 'register' })
  }
  if (place.kind === 'node' && place.fix && place.shelterAt) {
    const d = Math.round(metres(place.fix, place.shelterAt))
    if (d > LIMITS.nodeOffset) f.push({ rule: 'L7', sev: 'WARN', text: `Node reports a position ${d} m from its shelter (limit ${LIMITS.nodeOffset} m). It may be bound to the wrong shelter.`, source: 'node GNSS fix' })
  }
  if (medical) {
    const s = slopeAt(world.ctx.terrain, p)
    if (s != null && s > LIMITS.slopeMedical) f.push({ rule: 'L8', sev: 'NOTE', text: `Ground slope about ${s} % at the pin (limit ${LIMITS.slopeMedical} %).`, source: 'Copernicus DEM · ESTIMATED, includes buildings' })
  }
  return f.sort((a, b) => SEV_RANK[a.sev] - SEV_RANK[b.sev])
}

// An officer override hides a finding's severity, never the finding: it stays listed with the reason.
export function applyOverrides(findings, overrides, placeId, now = Date.now()) {
  return findings.map((x) => {
    const o = overrides.filter((v) => v.place === placeId && v.rule === x.rule && Date.parse(v.expires) > now).pop()
    return o ? { ...x, override: o } : x
  })
}

// Live health: the console never shows a plain OK while a sensor is over its alarm line.
export const HEALTH = { coWarn: 30, coAlarm: 50, co2Warn: 1500, co2Alarm: 5000, tempWarn: 16 }
export function sensorAlarm(env) {
  if (!env) return null
  if (env.gas_alarm) return 'gas detector tripped'
  if (env.co_ppm >= HEALTH.coAlarm) return `CO ${env.co_ppm} ppm (alarm ${HEALTH.coAlarm})`
  if (env.co2_ppm >= HEALTH.co2Alarm) return `CO₂ ${env.co2_ppm} ppm (alarm ${HEALTH.co2Alarm})`
  if (env.smoke) return 'smoke'
  return null
}
