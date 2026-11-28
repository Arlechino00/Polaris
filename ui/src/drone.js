// Our own recon drone on the chart (DRONE-TRACK-1). Civil scope: never a tracked threat drone (FIELD-1).
// With data/out/drone_track.jsonl the console plays the producer's fixes, interpolated (live when fresh, else a
// replay loop). Without it, it flies a SIMULATED sortie along the SITE-2 drone queue: launch at ISU Galați,
// transit, recon hover, sensor drop, next site, return. Every frame says which of the two it is.

// Top-down quadcopter: body with a nose (the heading), four arms, four rotors with blades.
export const droneSvg = (size = 18, cls = '') => `<svg class="ic drone-ic ${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true">
  <g fill="none" stroke="currentColor" stroke-linecap="round">
    <path stroke-width="2" d="M9.6 9.6 6.7 6.7M14.4 9.6l2.9-2.9M9.6 14.4l-2.9 2.9M14.4 14.4l2.9 2.9"/>
    <g stroke-width="1.4"><circle cx="5" cy="5" r="3.6"/><circle cx="19" cy="5" r="3.6"/><circle cx="5" cy="19" r="3.6"/><circle cx="19" cy="19" r="3.6"/></g>
    <g class="props" stroke-width="1.6"><path d="M2.6 5h4.8"/><path d="M16.6 5h4.8"/><path d="M2.6 19h4.8"/><path d="M16.6 19h4.8"/></g>
  </g>
  <g fill="currentColor"><rect x="8.7" y="8.4" width="6.6" height="7.4" rx="2"/><path d="M10.3 8.6 12 5.9l1.7 2.7z"/></g>
</svg>`

export const BASE = { id: 'ISU Galați', lon: 28.055864, lat: 45.447872 } // OSM fire station (REAL DATA location)
const SIM = { speed: 20, alt: 60, launch: 4, hover: 20, drop: 5, landed: 12 } // SIMULATED sortie, seconds and m/s
const PHASE = { launch: 'Launching', transit: 'Flying to', recon: 'Recon over', drop: 'Dropping sensor at', return: 'Returning to', landed: 'Landed at' }

const R = 6371000
const rad = (d) => (d * Math.PI) / 180
function metres(a, b) {
  const x = rad(b.lon - a.lon) * Math.cos(rad((a.lat + b.lat) / 2))
  return Math.hypot(x, rad(b.lat - a.lat)) * R
}
function bearing(a, b) {
  const y = Math.sin(rad(b.lon - a.lon)) * Math.cos(rad(b.lat))
  const x = Math.cos(rad(a.lat)) * Math.sin(rad(b.lat)) - Math.sin(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.cos(rad(b.lon - a.lon))
  return ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360
}
const lerp = (a, b, t) => ({ lon: a.lon + (b.lon - a.lon) * t, lat: a.lat + (b.lat - a.lat) * t })

// SIMULATED sortie: one drone visits the queue in order, then returns to base.
function simPlan(targets) {
  const segs = [{ phase: 'launch', from: BASE, to: BASE, dur: SIM.launch, task: BASE.id }]
  let at = BASE
  for (const t of targets) {
    segs.push({ phase: 'transit', from: at, to: t, dur: metres(at, t) / SIM.speed, task: t.id })
    segs.push({ phase: 'recon', from: t, to: t, dur: SIM.hover, task: t.id })
    segs.push({ phase: 'drop', from: t, to: t, dur: SIM.drop, task: t.id })
    at = t
  }
  segs.push({ phase: 'return', from: at, to: BASE, dur: metres(at, BASE) / SIM.speed, task: BASE.id })
  segs.push({ phase: 'landed', from: BASE, to: BASE, dur: SIM.landed, task: BASE.id })
  return { segs, total: segs.reduce((s, x) => s + x.dur, 0) }
}
function simAt(plan, sec) {
  let t = sec % plan.total
  for (const s of plan.segs) {
    if (t <= s.dur) {
      const k = s.dur ? t / s.dur : 1
      const moving = s.phase === 'transit' || s.phase === 'return'
      return { pos: lerp(s.from, s.to, k), heading: moving ? bearing(s.from, s.to) : null, phase: s.phase, task: s.task, eta: moving ? s.dur - t : null, aim: moving ? s.to : null, alt: s.phase === 'landed' ? 0 : SIM.alt }
    }
    t -= s.dur
  }
  return null
}

// Producer fixes: live (newest fix under 15 s old, shown 2 s behind to interpolate) or a replay loop.
function trackAt(fixes, now) {
  const t0 = Date.parse(fixes[0].ts)
  const tn = Date.parse(fixes[fixes.length - 1].ts)
  const live = now - tn < 15000
  const t = live ? now - 2000 : t0 + ((now - t0) % Math.max(1000, tn - t0))
  let i = fixes.findIndex((f) => Date.parse(f.ts) > t)
  if (i <= 0) i = i === 0 ? 1 : fixes.length - 1
  const a = fixes[i - 1]
  const b = fixes[i] || a
  const span = Date.parse(b.ts) - Date.parse(a.ts)
  const k = span > 0 ? Math.min(1, Math.max(0, (t - Date.parse(a.ts)) / span)) : 1
  return { pos: lerp(a, b, k), heading: b.heading_deg ?? a.heading_deg ?? null, phase: a.phase, task: a.task, eta: null, aim: null, alt: a.alt_m, live, label: a.label || 'SIMULATED' }
}

export function createDrone(map, maplibregl, { onTrail, onAim }) {
  const el = document.createElement('div')
  el.className = 'drone-mk'
  el.innerHTML = `<div class="drone-chip">${droneSvg(26, 'drone-live')}</div><div class="drone-tag"><b></b><small></small></div>`
  const chip = el.querySelector('.drone-chip')
  const tagB = el.querySelector('.drone-tag b')
  const tagS = el.querySelector('.drone-tag small')
  const marker = new maplibregl.Marker({ element: el, anchor: 'top' }).setLngLat([BASE.lon, BASE.lat])
  let on = false
  let plan = null
  let planKey = ''
  let fixes = []
  let t0 = performance.now()
  let trail = []
  let lastTrail = 0
  let lastFrame = 0
  let heading = 0
  let names = {}

  function set({ track, targets }) {
    fixes = (track || []).filter((f) => f && f.ts && Number.isFinite(f.lon) && Number.isFinite(f.lat)).sort((a, b) => Date.parse(a.ts) - Date.parse(b.ts))
    names = Object.fromEntries((targets || []).map((t) => [t.id, t.name || t.id]))
    const key = (targets || []).map((t) => t.id).join(',')
    if (key !== planKey) { // a new queue restarts the sortie; an unchanged one keeps flying
      planKey = key
      plan = targets?.length ? simPlan(targets) : null
      t0 = performance.now()
      trail = []
    }
    const want = fixes.length > 1 || !!plan
    if (want && !on) marker.addTo(map)
    if (!want && on) marker.remove()
    on = want
  }

  function frame(now) {
    requestAnimationFrame(frame)
    if (!on || now - lastFrame < 33) return // about 30 frames a second is smooth enough
    lastFrame = now
    const st = fixes.length > 1 ? trackAt(fixes, Date.now()) : simAt(plan, (now - t0) / 1000)
    if (!st) return
    marker.setLngLat([st.pos.lon, st.pos.lat])
    if (st.heading != null) heading = st.heading
    chip.style.setProperty('--hdg', `${heading}deg`)
    el.dataset.phase = st.phase
    const where = names[st.task] || st.task || ''
    const eta = st.eta != null ? ` · ${Math.floor(st.eta / 60)}:${String(Math.round(st.eta % 60)).padStart(2, '0')}` : ''
    const b = `D1 · ${PHASE[st.phase] || st.phase} ${where}${eta}`
    const s = `${st.alt != null ? `${Math.round(st.alt)} m · ` : ''}${fixes.length > 1 ? `${st.label}${st.live ? ' · LIVE' : ' · REPLAY LOOP'}` : 'SIMULATED SORTIE'}`
    if (tagB.textContent !== b) tagB.textContent = b
    if (tagS.textContent !== s) tagS.textContent = s
    if (now - lastTrail > 1000) { // breadcrumbs once a second
      lastTrail = now
      if (st.phase === 'launch' || st.phase === 'landed') trail = []
      else trail = [...trail, [st.pos.lon, st.pos.lat]].slice(-240)
      onTrail(trail)
    }
    onAim(st.aim ? [[st.pos.lon, st.pos.lat], [st.aim.lon, st.aim.lat]] : null)
  }
  requestAnimationFrame(frame)
  return { set }
}
