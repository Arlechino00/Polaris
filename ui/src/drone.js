// Our own recon drone on the chart (DRONE-TRACK-1). Civil scope: never a tracked threat drone (FIELD-1).
// With data/out/drone_track.jsonl the console plays the producer's fixes, interpolated (live when fresh, else a
// replay loop). Without it, it flies a SIMULATED sortie along the SITE-2 drone queue: launch at ISU Galați, climb,
// transit, orbit the site for the recon check, drop the sensor, next site, return, land. Every frame says which.
//
// Smoothness: the drone and its lines are drawn every animation frame. The lines go on a canvas over the map
// (projected each frame), not through GeoJSON setData, which re-tiles in a worker and makes lines lag and jump.

import { createDroneCam } from './dronecam.js'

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
const SIM = { speed: 20, alt: 60, launch: 6, orbit: 22, orbitR: 35, drop: 5, land: 6, landed: 10 } // SIMULATED, s · m/s · m
const PHASE = { launch: 'Climbing at', transit: 'Flying to', recon: 'Recon over', drop: 'Dropping sensor at', return: 'Returning to', land: 'Landing at', landed: 'Landed at' }
const INK = '18,50,74'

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
const offset = (p, east, north) => ({ lon: p.lon + (east / (R * Math.cos(rad(p.lat)))) * (180 / Math.PI), lat: p.lat + (north / R) * (180 / Math.PI) })
// accelerate and brake over the first and last 15 % of a leg (smootherstep), cruise in between
function travel(k) {
  const a = 0.15
  if (k < a) return (a * (k / a) ** 2) / 2 / (1 - a)
  if (k > 1 - a) return 1 - (a * ((1 - k) / a) ** 2) / 2 / (1 - a)
  return (k - a / 2) / (1 - a)
}

// SIMULATED sortie: one drone visits the queue in order, then returns to base.
function simPlan(targets) {
  const segs = [{ phase: 'launch', from: BASE, to: BASE, dur: SIM.launch, task: BASE.id }]
  let at = BASE
  for (const t of targets) {
    // the orbit starts on the circle's south point, so the transit flies there, not to the centre
    const entry = offset(t, 0, -SIM.orbitR)
    segs.push({ phase: 'transit', from: at, to: entry, dur: metres(at, entry) / SIM.speed, task: t.id, target: t })
    segs.push({ phase: 'recon', from: entry, to: entry, dur: SIM.orbit, task: t.id, target: t })
    segs.push({ phase: 'drop', from: entry, to: t, dur: SIM.drop, task: t.id, target: t })
    at = t
  }
  segs.push({ phase: 'return', from: at, to: BASE, dur: metres(at, BASE) / SIM.speed, task: BASE.id, target: BASE })
  segs.push({ phase: 'land', from: BASE, to: BASE, dur: SIM.land, task: BASE.id })
  segs.push({ phase: 'landed', from: BASE, to: BASE, dur: SIM.landed, task: BASE.id })
  return { segs, total: segs.reduce((s, x) => s + x.dur, 0) }
}
function simAt(plan, sec) {
  let t = sec % plan.total
  const done = []
  for (const s of plan.segs) {
    if (t > s.dur) {
      if (s.phase === 'drop') done.push(s.target)
      t -= s.dur
      continue
    }
    const k = s.dur ? t / s.dur : 1
    let pos = s.from
    let heading = null
    let alt = SIM.alt
    if (s.phase === 'transit' || s.phase === 'return') {
      pos = lerp(s.from, s.to, travel(k))
      heading = bearing(s.from, s.to)
    } else if (s.phase === 'recon') { // one counter-clockwise lap around the site, nose along the circle
      const th = -Math.PI / 2 + 2 * Math.PI * k
      pos = offset(s.target, SIM.orbitR * Math.cos(th), SIM.orbitR * Math.sin(th))
      heading = (360 - ((th * 180) / Math.PI)) % 360
    } else if (s.phase === 'drop') { // drift to the centre and descend to drop height
      pos = lerp(s.from, s.to, travel(k))
      alt = SIM.alt - 35 * Math.sin(Math.PI * k)
    } else if (s.phase === 'launch') alt = SIM.alt * travel(k)
    else if (s.phase === 'land') alt = SIM.alt * (1 - travel(k))
    else if (s.phase === 'landed') alt = 0
    const legLeft = s.phase === 'transit' || s.phase === 'return' ? s.dur - t : null
    return { pos, heading, phase: s.phase, task: s.task, eta: legLeft, target: s.target || null, alt, done, restart: plan.total - (sec % plan.total) < 0.05 }
  }
  return null
}

// Producer fixes: live (started, newest fix under 15 s old, shown 2 s behind to interpolate) or a replay loop.
// A committed sample (replay) never reads live, even when its timestamps fall around now.
function trackAt(fixes, now, replay) {
  const t0 = Date.parse(fixes[0].ts)
  const tn = Date.parse(fixes[fixes.length - 1].ts)
  const live = !replay && now >= t0 - 5000 && now - tn < 15000
  const scale = fixes[fixes.length - 1].time_scale || 1
  const loop = Math.max(1000, tn - t0)
  const t = live ? now - 2000 : t0 + ((((now - t0) % loop) + loop) % loop) // positive modulo: a track stamped later still loops
  let i = fixes.findIndex((f) => Date.parse(f.ts) > t)
  if (i <= 0) i = i === 0 ? 1 : fixes.length - 1
  const a = fixes[i - 1]
  const b = fixes[i] || a
  const span = Date.parse(b.ts) - Date.parse(a.ts)
  const k = span > 0 ? Math.min(1, Math.max(0, (t - Date.parse(a.ts)) / span)) : 1
  const done = fixes.filter((f) => f.phase === 'drop' && Date.parse(f.ts) <= t).map((f) => ({ lon: f.lon, lat: f.lat }))
  return { pos: lerp(a, b, k), heading: b.heading_deg ?? a.heading_deg ?? null, phase: a.phase, task: a.task, eta: null, target: null, alt: a.alt_m, live, scale, label: a.label || 'SIMULATED', done }
}

export function createDrone(map, maplibregl) {
  const cam = createDroneCam(map, maplibregl)
  const el = document.createElement('div')
  el.className = 'drone-mk'
  el.innerHTML = `<div class="drone-chip">${droneSvg(26, 'drone-live')}</div><div class="drone-tag"><b></b><small></small></div>`
  const chip = el.querySelector('.drone-chip')
  const tagB = el.querySelector('.drone-tag b')
  const tagS = el.querySelector('.drone-tag small')
  const marker = new maplibregl.Marker({ element: el, anchor: 'top', offset: [0, -20], subpixelPositioning: true }).setLngLat([BASE.lon, BASE.lat])

  // the lines: a canvas over the map, sized to it, redrawn each frame
  const cv = document.createElement('canvas')
  cv.className = 'drone-cv'
  map.getCanvasContainer().appendChild(cv)
  const ctx = cv.getContext('2d')
  function size() {
    const c = map.getCanvas()
    const dpr = window.devicePixelRatio || 1
    cv.width = c.clientWidth * dpr
    cv.height = c.clientHeight * dpr
    cv.style.width = `${c.clientWidth}px`
    cv.style.height = `${c.clientHeight}px`
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  }
  size()
  map.on('resize', size)

  let on = false
  let plan = null
  let planKey = ''
  let fixes = []
  let replay = false
  let t0 = performance.now()
  let trail = []
  let lastCrumb = 0
  let shown = null // displayed heading, eased the short way round
  let names = {}
  let sites = {}

  function set({ track, targets, replay: r = false, sites: sf }) {
    replay = r
    if (sf) sites = Object.fromEntries(sf.filter((f) => f.geometry?.type === 'Point').map((f) => [f.properties?.id, { ...f.properties, lon: f.geometry.coordinates[0], lat: f.geometry.coordinates[1] }]))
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
    if (!want && on) {
      marker.remove()
      cam.hide()
      ctx.clearRect(0, 0, cv.width, cv.height)
    }
    on = want
  }

  const px = (p) => map.project([p.lon, p.lat])
  function draw(st) {
    ctx.clearRect(0, 0, cv.width, cv.height)
    const here = px(st.pos)
    ctx.lineCap = 'round'
    if (trail.length) { // where it has been: dotted, fading toward the tail
      for (let i = 1; i < trail.length; i++) {
        const a = px(trail[i - 1])
        const b = i === trail.length - 1 ? here : px(trail[i])
        ctx.strokeStyle = `rgba(${INK},${0.15 + 0.45 * (i / trail.length)})`
        ctx.lineWidth = 2.5
        ctx.setLineDash([0.1, 5])
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke()
      }
    }
    if (st.target && (st.phase === 'transit' || st.phase === 'return')) { // where it is going: thin dashed, marching
      const to = px(st.target)
      ctx.strokeStyle = `rgba(${INK},.6)`
      ctx.lineWidth = 1.5
      ctx.setLineDash([6, 5])
      ctx.lineDashOffset = -(performance.now() / 60) % 11
      ctx.beginPath(); ctx.moveTo(here.x, here.y); ctx.lineTo(to.x, to.y); ctx.stroke()
      ctx.lineDashOffset = 0
    }
    if (st.target && (st.phase === 'recon' || st.phase === 'drop')) { // the recon orbit around the site
      const c = px(st.target)
      const r = Math.abs(px(offset(st.target, SIM.orbitR, 0)).x - c.x)
      ctx.strokeStyle = `rgba(${INK},.55)`
      ctx.lineWidth = 1.5
      ctx.setLineDash([3, 4])
      ctx.beginPath(); ctx.arc(c.x, c.y, r, 0, Math.PI * 2); ctx.stroke()
    }
    ctx.setLineDash([])
    for (const d of st.done || []) { // sensors already dropped this sortie: a small filled square
      const p = px(d)
      ctx.fillStyle = `rgb(${INK})`
      ctx.strokeStyle = '#fff'
      ctx.lineWidth = 2
      ctx.beginPath(); ctx.rect(p.x - 5, p.y - 5, 10, 10); ctx.fill(); ctx.stroke()
    }
  }

  function frame(now) {
    requestAnimationFrame(frame)
    if (!on) return
    const st = fixes.length > 1 ? trackAt(fixes, Date.now(), replay) : simAt(plan, (now - t0) / 1000)
    if (!st) return
    marker.setLngLat([st.pos.lon, st.pos.lat])
    if (st.heading != null) {
      if (shown == null) shown = st.heading
      const diff = ((st.heading - shown + 540) % 360) - 180 // the short way round
      shown = (shown + diff * 0.12 + 360) % 360
      chip.style.setProperty('--hdg', `${shown.toFixed(1)}deg`)
    }
    el.dataset.phase = st.phase
    const where = names[st.task] || st.task || ''
    const eta = st.eta != null ? ` · ${Math.floor(st.eta / 60)}:${String(Math.floor(st.eta % 60)).padStart(2, '0')}` : ''
    const b = `D1 · ${PHASE[st.phase] || st.phase} ${where}${eta}`
    const what = fixes.length > 1 ? `${st.label}${st.live ? ' · LIVE' : ' · REPLAY LOOP'}${st.scale > 1 ? ` · ×${st.scale}` : ''}` : 'SIMULATED SORTIE'
    const s = `${st.alt != null ? `${Math.round(st.alt)} m · ` : ''}${what}`
    if (tagB.textContent !== b) tagB.textContent = b
    if (tagS.textContent !== s) tagS.textContent = s
    if (st.phase === 'landed' || st.restart) trail = []
    else if (now - lastCrumb > 200) { // breadcrumbs five times a second; the line's tip follows the drone every frame
      lastCrumb = now
      trail.push(st.pos)
      if (trail.length > 900) trail.shift()
    }
    draw(st)
    cam.show(st, sites[st.task], names[st.task]) // hides itself outside recon and drop
  }
  requestAnimationFrame(frame)
  return { set }
}
