import '@fontsource/barlow/400.css'
import '@fontsource/barlow/500.css'
import '@fontsource/barlow/600.css'
import '@fontsource/barlow/700.css'
import '@fontsource/barlow/500-italic.css'
import '@fontsource/barlow-condensed/500.css'
import '@fontsource/barlow-condensed/600.css'
import '@fontsource/barlow-condensed/700.css'
import 'maplibre-gl/dist/maplibre-gl.css'
import './style.css'
import { createChart } from './map.js'
import { droneSvg } from './drone.js'
import { openChartFull } from './chartfull.js'
import { initSplit } from './split.js'
import { can, role, session } from './auth.js'
import { addButton, addForm, bindForm, sitesTab, decisionCards, escalationCards, minutesBetween, nodesTab, registryDetail, registryList, routeNotes, shelterDetail, shelterList } from './rail.js'
import { destroyCharts, drawCharts } from './charts.js'
import { applyOverrides, buildContext, checkPlace, sensorAlarm } from './checks.js'
import { dtg, esc, hm, local, truthOf } from './fmt.js'

const POLL_MS = 2000
const IFACE3 = ['places', 'assignment', 'routes', 'blocks', 'hazard']
const TRUTH_ORDER = ['LIVE HW', 'REAL DATA', 'REPLAY', 'SCENARIO', 'SIMULATED', 'STUB']
const $ = (id) => document.getElementById(id)

const state = { sites: null, corridors: null, siteOvr: null, files: null, manifest: null, events: [], decisions: [], escalations: [], escDecisions: [], ellipse: null, source: null, lastOk: 0, error: null, sel: null, tab: null, pending: null, decisionError: null, overrides: [], ctx: null, ovrOpen: null, layerTick: 0, regRows: [], adding: null, addError: null, reveal: null }

async function getJson(url) {
  const r = await fetch(url, { cache: 'no-store' })
  if (!r.ok) throw new Error(`${url} answered ${r.status}`)
  return r.json()
}
async function getLines(url) {
  const r = await fetch(url, { cache: 'no-store' })
  if (!r.ok) return []
  const lines = (await r.text()).split('\n').flatMap((l) => {
    try {
      return l.trim() ? [JSON.parse(l)] : []
    } catch {
      return [] // half-written last line; it lands on the next poll
    }
  })
  lines.sample = r.headers.get('X-Track') === 'sample'
  return lines
}

async function poll() {
  try {
    const man = await getJson('/iface3/manifest.json')
    if (!state.files || man.generated_at !== state.manifest?.generated_at) {
      const got = await Promise.all(IFACE3.map((n) => getJson(`/iface3/${n}.${n === 'assignment' ? 'json' : 'geojson'}`)))
      state.files = Object.fromEntries(IFACE3.map((n, i) => [n, got[i]]))
      state.manifest = man
    }
    ;[state.events, state.decisions, state.ellipse, state.escalations, state.escDecisions] = await Promise.all([
      getLines('/iface2/events.jsonl'),
      getLines('/ui/decisions.jsonl'),
      getJson('/ui/alert_ellipse.json').catch(() => null),
      getLines('/iface2/escalations.jsonl'),
      Promise.all([getLines('/iface2/officer_decisions.jsonl'), getLines('/ui/escalation_decisions.jsonl')]).then(([a, b]) => [...a, ...b]),
    ])
    state.second = await getLines('/iface2/second_opinions.jsonl').catch(() => [])
    state.overrides = await getLines('/ui/overrides.jsonl')
    // SITE-1 candidates (with SITE-2 drone status) and CORRIDOR-1 lines; an empty layer when not produced yet
    ;[state.sites, state.corridors] = await Promise.all(['sites', 'corridors'].map((n) => getJson(`/iface3/${n}.geojson`).catch(() => null)))
    state.track = await getLines('/iface3/drone_track.jsonl').catch(() => [])
    if (chart) chart.setDrone({ track: state.track, replay: !!state.track.sample, targets: droneTargets(), sites: state.sites?.features || [] })
    state.regRows = [...(await getLines('/ui/registry.jsonl')), ...(await getLines('/ui/registry_restricted.jsonl'))].sort((a, b) => String(a.ts).localeCompare(String(b.ts)))
    const reg = foldRegistry(state.regRows) // a node bound in the register reports for its shelter
    // only onto a place that exists: a bind to an unknown or retired place must never hide a node's alarm
    const known = new Set([...(state.files.places.features || []).map((x) => x.properties.id), ...reg.places.map((p) => p.id)])
    state.events = state.events.map((e) => (known.has(reg.binds[e.node_id]) ? { ...e, node: reg.binds[e.node_id] } : e))
    state.source ||= await getJson('/api/source').catch(() => null)
    state.lastOk = Date.now()
    state.error = null
  } catch (e) {
    state.error = e.message
  }
  render()
  setTimeout(poll, POLL_MS)
}

// The register is an append-only log: fold it into current places, node bindings and contacts.
function foldRegistry(rows) {
  const places = {}
  const binds = {}
  const contacts = {}
  for (const r of rows) {
    if (r.op === 'create') places[r.id] = { ...r.data, id: r.id, kind: r.kind, by: r.by, ts: r.ts }
    else if (r.op === 'retire') {
      delete places[r.id]
      if (r.id.startsWith('N-')) delete binds[r.id.slice(2)]
      for (const k in binds) if (binds[k] === r.id) delete binds[k] // nodes in a retired place report as themselves again
    } else if (r.op === 'bind') binds[r.node_id] = r.place
    else if (r.op === 'contact') contacts[r.id] = r
  }
  return { places: Object.values(places), binds, contacts }
}

// Everything the screen shows, derived from the files. Pure, so render() can skip unchanged frames.
function viewModel() {
  const f = state.files
  const places = (f.places.features || []).map((x) => x.properties)
  const byId = Object.fromEntries(places.map((p) => [p.id, p]))
  const flows = f.assignment.flows || []
  const flowsTo = {}
  for (const fl of flows) if (fl.place) (flowsTo[fl.place] ||= []).push(fl)
  const lastDecision = {}
  for (const d of state.decisions) lastDecision[d.place] = d
  const now = state.manifest.generated_at
  const lastRx = {}
  for (const e of state.events) if (e.rx_ts && e.auth !== 'gateway') lastRx[e.node] = e.rx_ts
  const staleMin = {}
  for (const p of places) if (p.freshness === 'STALE' && lastRx[p.id]) staleMin[p.id] = minutesBetween(lastRx[p.id], now)
  const reqs = f.assignment.evacuation_requests || []
  const reg = foldRegistry(state.regRows)
  const pins = (f.places.features || []).map((x) => ({ id: x.properties.id, kind: x.properties.kind, lon: x.geometry.coordinates[0], lat: x.geometry.coordinates[1] }))
    .concat(reg.places.map((p) => ({ id: p.id, kind: p.kind, lon: p.lon, lat: p.lat })))
  const world = { ctx: state.ctx, cordon: f.hazard.features?.[0]?.geometry || null, places: pins }
  const findings = state.ctx ? Object.fromEntries(pins.map((p) => [p.id, applyOverrides(checkPlace(p, world), state.overrides, p.id)])) : {}
  const a = state.adding
  const addFindings = a?.lon != null && state.ctx ? checkPlace({ id: 'NEW', kind: a.kind, lon: a.lon, lat: a.lat }, world) : []
  const lastEnvBy = {}
  for (const e of state.events) if (e.type === 'shelter_env') lastEnvBy[e.node] = e
  const alarm = Object.fromEntries(places.map((p) => [p.id, sensorAlarm(lastEnvBy[p.id])]))
  const escDecided = Object.fromEntries(state.escDecisions.map((d) => [d.id, d]))
  // The gateway appends an update line under the same id while an escalation is open: one card per id, latest evidence.
  const escalations = [...new Map(state.escalations.map((e) => [e.id, e])).values()]
  return {
    findings, alarm, ovrOpen: state.ovrOpen, reg, adding: state.adding, addFindings, addError: state.addError, reveal: state.reveal,
    coordinator: state.source?.view !== 'public',
    write: can('write'), // false for viewers, technicians and administrators when sign-in is on
    sites: state.sites?.features || [], corridors: state.corridors?.features || [], corridorWeather: state.corridors?.weather, nodeClosures: state.manifest?.node_closures, siteOvr: state.siteOvr,
    escalations,
    escDecided,
    escNodes: new Set(escalations.filter((e) => !escDecided[e.id]).map((e) => e.event?.node)),
    places, byId, flowsTo, lastDecision, lastRx, staleMin,
    assignment: f.assignment,
    routes: f.routes?.features || [],
    second: Object.fromEntries([...(state.second || [])].sort((x, y) => String(x.rx_ts).localeCompare(String(y.rx_ts))).map((r) => [r.id, r])), // latest row per id wins
    events: state.events,
    pendingPlaces: new Set(reqs.filter((r) => lastDecision[r.place]?.action !== 'approve').map((r) => r.place)),
    sel: state.sel,
    pending: state.pending,
    decisionError: state.decisionError,
  }
}

function truthLabels() {
  const f = state.files
  const s = new Set(['REAL DATA']) // the OSM basemap
  for (const x of f.places.features || []) s.add(truthOf(x.properties))
  for (const fc of [f.routes, f.blocks, f.hazard]) {
    for (const x of fc.features || []) for (const k of ['label', 'source']) if (TRUTH_ORDER.includes(x.properties[k])) s.add(x.properties[k])
  }
  if (TRUTH_ORDER.includes(f.assignment.label)) s.add(f.assignment.label)
  if (String(state.manifest.walk_model || '').includes('STUB')) s.add('STUB')
  if (state.ellipse?.label) s.add(state.ellipse.label)
  return TRUTH_ORDER.filter((t) => s.has(t))
}

function layerLabel(fc, keys = ['label']) {
  const vals = new Set((fc?.features || []).flatMap((x) => keys.map((k) => x.properties[k]).filter(Boolean)))
  return vals.size ? `<span class="tgs">${[...vals].map((v) => `<span class="tg">${esc(v)}</span>`).join('')}</span>` : '<span class="none">none</span>'
}

function keyHtml() {
  const f = state.files
  const walk = String(state.manifest.walk_model || '')
  const L = chart?.layers || {}
  const bgBtn = (id, name) => `<button type="button" class="seg-b" data-bg="${id}" aria-pressed="${(L.bg || 'chart') === id}"${id !== 'chart' && L[id]?.ok === false ? ' disabled' : ''}>${name}</button>`
  const bgNote = L.bg === 'sat' ? [L.sat.short, 'REAL DATA'] : L.bg === 'terrain' ? [L.terrain.short, 'REAL DATA'] : ['OpenStreetMap', 'REAL DATA']
  const T = L.bg === 'terrain' && L.terrain?.ok ? L.terrain : null
  const sw = (url, size) => `<i class="sw" style="background-image:url(${url});background-size:${size}px"></i>`
  const terrainRows = T ? `<p class="lbl sub">Relief · GLO-30 <span class="tg">REAL DATA</span></p>
  <div class="row"><i class="sw shade"></i>Hill shading · lit from NW</div>
  <div class="row"><svg width="34" height="12" aria-hidden="true"><path d="M0 3.5H34" stroke="#8A5A2B" stroke-width="1"/><path d="M0 9H34" stroke="#8A5A2B" stroke-width="2.4"/></svg>Contours ${T.step} m · bold 50 m</div>
  <div class="row">${sw(T.hatch, 10)}<span>Under ${T.low} m above the Danube <span class="tg sm">ESTIMATED</span></span></div>
  <p class="lbl sub">Land cover · OSM <span class="tg">REAL DATA</span></p>
  ${T.cover.map((k) => `<div class="row">${sw(k.url, k.size)}${esc(k.name)}</div>`).join('')}` : ''
  const ovl = (id, name, tag) => {
    const x = L[id] || {}
    return `<label class="lyr${x.ok === false && id !== 'rain' ? ' off' : ''}"><input type="checkbox" data-layer="${id}"${x.on ? ' checked' : ''}${x.ok === false && id !== 'rain' ? ' disabled' : ''}><span><b>${name}</b> <span class="tg">${tag}</span><small>${esc(x.short || '')}</small></span></label>`
  }
  return `<summary><span class="lbl">Map key</span><svg class="chev" width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg></summary>
  <p class="lbl sub">Background</p>
  <div class="seg" role="group" aria-label="Background">${bgBtn('chart', 'Chart')}${bgBtn('sat', 'Satellite')}${bgBtn('terrain', 'Terrain')}</div>
  <p class="bgnote">${esc(bgNote[0])} <span class="tg">${bgNote[1]}</span></p>
  ${terrainRows}
  <p class="lbl sub">Overlays</p>
  ${ovl('fac', 'Facilities', 'REAL DATA')}
  ${state.source?.offline ? '' : ovl('rain', 'Rain radar', L.rain?.ok ? 'LIVE' : 'OFF')}
  <p class="lbl sub">Line form</p>
  <div class="row"><svg width="34" height="10"><path d="M0 5H34" stroke="#12324A" stroke-width="3"/></svg>Live · route clear</div>
  <div class="row"><svg width="34" height="10"><path d="M0 5H34" stroke="#12324A" stroke-width="3" stroke-dasharray="7 5"/></svg>Estimated · unsure</div>
  <div class="row"><i class="hk"></i>Stale</div>
  <div class="row"><svg width="34" height="12"><path d="M0 6H34" stroke="#12324A" stroke-width="3"/><path d="M13 0L21 12" stroke="#C8102E" stroke-width="4"/></svg>Unusable · blocked</div>
  <div class="row"><svg width="34" height="10"><path d="M1 5H33" stroke="#B0257D" stroke-width="3"/></svg>Cordon · alert</div>
  <div class="row"><svg width="34" height="10"><path d="M2 5H33" stroke="#12324A" stroke-width="3" stroke-linecap="round" stroke-dasharray="0.1 6"/></svg>Walking path${walk.includes('STUB') ? ' · straight line' : ''}</div>
  ${state.corridors?.features?.length ? '<div class="row"><svg width="34" height="10"><path d="M2 5H33" stroke="#12324A" stroke-width="7"/><path d="M2 5H33" stroke="#fff" stroke-width="3"/></svg>Supply corridor · couriers</div>' : ''}
  ${droneTargets().length || state.track?.length > 1 ? `<div class="row"><span class="key-ic">${droneSvg(22)}</span>Recon drone · ${state.track?.length > 1 ? 'track' : 'SIMULATED sortie'}</div>` : ''}
  ${state.sites?.features?.length ? '<div class="row"><svg width="34" height="18" viewBox="0 0 34 18"><rect x="11" y="3" width="12" height="12" rx="2" transform="rotate(45 17 9)" fill="#fff" stroke="#12324A" stroke-width="2" stroke-dasharray="3 2"/></svg>Candidate site · dashed until verified</div>' : ''}
  <div class="layers">
    <div class="row">Shelters ${layerLabel(f.places)}</div>
    <div class="row">Routes ${layerLabel(f.routes, ['source', 'label'])}</div>
    <div class="row">Cordon ${layerLabel(f.hazard)}</div>
    ${walk ? `<div class="row">Walk times <span class="tgs"><span class="tg">${walk.includes('STUB') ? 'STUB' : 'REAL DATA'}</span></span></div>` : ''}
    <div class="row">Basemap <span class="tgs"><span class="tg">REAL DATA</span></span></div>
  </div>
  <div class="layers codes">
    <p class="lbl">Codes</p>
    <p><b>S1</b> shelter · <b>M1</b> medical tent</p>
    <p><b>B01</b> block of people to place</p>
    <p><b>R1</b> checked road</p>
  </div>`
}

function auditHtml() {
  const e = state.ellipse
  if (!e) return '<span class="lbl">Galileo alert audit</span><span class="pending">Not computed yet.</span>'
  return `<span class="lbl">Galileo alert audit</span>
    <svg width="30" height="16" aria-hidden="true"><ellipse cx="15" cy="8" rx="13" ry="6" fill="none" stroke="#B0257D" stroke-width="1.5"/></svg>
    <span>Alert ellipse <b>${esc(e.ellipse_km2)} km²</b> for a <b>${esc(e.cordon_km2)} km²</b> cordon${e.cordon_km2 > 0 ? ` (+${Math.round((e.ellipse_km2 / e.cordon_km2 - 1) * 100)} % area)` : ''} · <b>${esc(e.pop_alerted_outside)}</b> residents alerted outside · <b>${esc(e.blocks_missed)}</b> blocks missed</span>
    ${e.label ? `<span class="tg">${esc(e.label)}</span>` : ''}`
}

let chart
let lastKey = ''
const TABS = ['decide', 'shelters', 'sites', 'nodes']
let shownSeries = { place: null, list: [] }

function render() {
  renderFeed()
  if (!state.files) return
  const key = JSON.stringify([state.manifest.generated_at, state.second?.length, state.events.length, state.decisions.length, state.escalations.length, state.escDecisions.length, state.overrides.length, !!state.ctx, state.ovrOpen, state.layerTick, state.regRows.length, state.adding, state.addError, state.reveal, state.ellipse?.generated_at, JSON.stringify(state.sites)?.length, JSON.stringify(state.corridors)?.length, state.siteOvr, state.sel, state.tab, state.pending, state.decisionError])
  if (key === lastKey) return
  lastKey = key

  const focusKey = document.activeElement?.dataset?.k
  const v = viewModel()
  const hz = state.files.hazard.features?.[0]?.properties
  const what = hz?.source ? hz.source[0].toUpperCase() + hz.source.slice(1) : 'No active cordon'
  $('title').textContent = `Galați · ${what}`
  $('incident').textContent = hz ? `Issued ${dtg(hz.issued_at)} · ${hm(hz.issued_at)} local` : '' // the Polaris lockup already names the console
  const truths = truthLabels()
  const scn = $('scn')
  scn.hidden = !truths.includes('SCENARIO')
  scn.innerHTML = '<span class="tg on">SCENARIO</span>All figures fictional'
  $('truth-tags').innerHTML = truths.map((t) => `<span class="tg on">${esc(t)}</span>`).join('')
  $('key').innerHTML = keyHtml()
  $('audit').innerHTML = auditHtml()

  const d = decisionCards(v)
  const e = escalationCards(v)
  const waiting = d.waiting + e.waiting
  const nodes = nodesTab(v)
  const shelters = v.places.filter((p) => p.kind === 'shelter')
  const troubled = shelters.filter((p) => p.status !== 'ok' || p.freshness === 'STALE').length
  state.tab ||= role() === 'technician' ? 'nodes' : waiting ? 'decide' : 'shelters' // first load only; afterwards the officer's choice stands
  setBadge('n-decide', waiting, waiting > 0)
  setBadge('n-shelters', troubled ? `${troubled}/${shelters.length}` : shelters.length, troubled > 0)
  setBadge('n-nodes', nodes.count, nodes.count > 0)
  const open = v.sites.filter((x) => ['RANKED', 'VERIFIED'].includes(x.properties.suitability))
  setBadge('n-sites', v.sites.length ? open.length : '', open.some((x) => x.properties.suitability === 'VERIFIED'))
  for (const t of TABS) {
    const on = state.tab === t
    $(`tab-${t}`).setAttribute('aria-selected', on)
    $(`tab-${t}`).tabIndex = on ? 0 : -1
    $(`p-${t}`).hidden = !on
  }
  destroyCharts()
  if (state.tab === 'decide') $('p-decide').innerHTML = (waiting ? '' : '<p class="quiet">Nothing waits for your approval.</p>') + d.html + e.html + routeNotes(v)
  if (state.tab === 'nodes') {
    $('p-nodes').innerHTML = nodes.html + bindForm(v)
    drawCharts($('p-nodes'), nodes.series)
  }
  if (state.tab === 'sites') $('p-sites').innerHTML = sitesTab(v)
  if (state.tab === 'shelters') {
    const regDet = state.sel && !v.byId[state.sel] ? registryDetail(v, state.sel) : null
    if (state.adding) $('p-shelters').innerHTML = addForm(v)
    else if (regDet) $('p-shelters').innerHTML = regDet
    else if (state.sel && v.byId[state.sel]) {
      const det = shelterDetail(v, state.sel)
      $('p-shelters').innerHTML = det.html
      drawCharts($('p-shelters'), det.series)
      shownSeries = { place: state.sel, list: det.series } // for the full-screen view
    } else $('p-shelters').innerHTML = addButton(v) + shelterList(v) + registryList(v)
  }

  const assigned = new Set(state.files.assignment.flows.filter((x) => x.place).map((x) => x.block))
  const related = new Set((v.flowsTo[state.sel] || []).map((x) => x.block))
  chart.update({ ...state.files, sites: state.sites, corridors: state.corridors, ellipse: state.ellipse, assigned, related, sel: state.sel, registry: v.reg.places.filter((p) => !v.byId[p.id]), addingPin: state.adding?.lon != null ? state.adding : null }).then(() => {
    if (focusKey) document.querySelector(`[data-k="${CSS.escape(focusKey)}"]`)?.focus()
  })
}

function setBadge(id, value, alert) {
  const b = $(id)
  b.textContent = value || value === 0 ? value : ''
  b.classList.toggle('on', !!alert)
}

function renderFeed() {
  const el = $('feed')
  if (!state.manifest) {
    el.textContent = state.error ? `Engine output not found: ${state.error}` : 'Loading engine output…'
    el.classList.toggle('bad', !!state.error)
    return
  }
  el.classList.toggle('bad', !!state.error)
  const g = state.manifest.generated_at
  const clock = `<span class="clock"><b>${dtg(g)}</b><small>${local(g)}</small></span>`
  // the label keeps the clock from reading as the current time, and says when it is the committed sample
  const what = state.source?.iface3?.endsWith('sample') ? 'Sample data' : 'Data'
  el.innerHTML = state.error ? `<span class="fl">Engine unreachable<br>showing</span>${clock}` : `<span class="fl">${what}</span>${clock}`
}

// Selecting a shelter (map marker, row or node) opens its analysis in the Shelters tab.
function select(id) {
  state.sel = state.sel === id && state.tab === 'shelters' ? null : id
  if (state.sel) state.tab = 'shelters'
  render()
  if (state.sel) chart.focus(state.sel, state.files.places)
  document.querySelector('.rail').scrollTop = 0 // open the analysis at its top, back button visible
}

function setTab(t, focus) {
  state.tab = t
  render()
  if (focus) $(`tab-${t}`).focus()
}

async function decideEscalation(btn) {
  const id = btn.dataset.id
  state.pending = id
  state.decisionError = null
  render()
  try {
    const r = await fetch('/api/escalation', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, decision: btn.dataset.esc }),
    })
    const body = await r.json()
    if (!r.ok) throw new Error(body.error || `server answered ${r.status}`)
    state.escDecisions = [...state.escDecisions, body]
  } catch (err) {
    state.decisionError = { place: id, msg: `Not saved: ${err.message}. Is the console server running?` }
  }
  state.pending = null
  render()
}

async function decide(btn) {
  const place = btn.dataset.place
  state.pending = place
  state.decisionError = null
  render()
  try {
    const r = await fetch('/api/decision', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ place, action: btn.dataset.act, request_reason: btn.dataset.reason, engine_generated_at: state.manifest.generated_at }),
    })
    const body = await r.json()
    if (!r.ok) throw new Error(body.error || `server answered ${r.status}`)
    state.decisions = [...state.decisions, body]
  } catch (e) {
    state.decisionError = { place, msg: `Not saved: ${e.message}. Is the console server running?` }
  }
  state.pending = null
  render()
}

async function saveOverride(form) {
  const [place, rule] = form.dataset.ovrForm.split('|')
  const data = Object.fromEntries(new FormData(form))
  state.pending = form.dataset.ovrForm
  state.decisionError = null
  try {
    const r = await fetch('/api/override', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ place, rule, code: data.code, text: data.text }) })
    const body = await r.json()
    if (!r.ok) throw new Error(body.error || `server answered ${r.status}`)
    state.overrides = [...state.overrides, body]
    state.ovrOpen = null
  } catch (err) {
    state.decisionError = { place: form.dataset.ovrForm, msg: `Not saved: ${err.message}` }
  }
  state.pending = null
  render()
}
async function registryPost(body, key) {
  state.pending = key
  state.decisionError = null
  state.addError = null
  render()
  try {
    const r = await fetch('/api/registry', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    const rec = await r.json()
    if (!r.ok) throw new Error(rec.error || `server answered ${r.status}`)
    state.regRows = [...state.regRows, rec]
    return rec
  } catch (err) {
    if (key === 'add') state.addError = `Not saved: ${err.message}`
    else state.decisionError = { place: key, msg: `Not saved: ${err.message}` }
    return null
  } finally {
    state.pending = null
    render()
  }
}
// The drone queue as flight targets (SITE-2 order); excluded and rejected sites are never flown.
function droneTargets() {
  return (state.sites?.features || []).filter((f) => f.properties.drone_rank).sort((a, b) => a.properties.drone_rank - b.properties.drone_rank)
    .map((f) => ({ id: f.properties.id, lon: f.geometry.coordinates[0], lat: f.geometry.coordinates[1] }))
}

// Approve a SITE-1 candidate: the officer finishes it as a normal register entry (name, phone, location checks),
// linked to the site. A RANKED site needs a reason code (approved before the SITE-2 drone check).
function approveSite(id, override) {
  const f = (state.sites?.features || []).find((x) => x.properties.id === id)
  if (!f) return
  const p = f.properties
  const [lon, lat] = f.geometry.coordinates
  state.adding = { kind: p.kind === 'medpoint' ? 'medical_tent' : 'shelter', lon, lat, site: id, override: p.suitability === 'VERIFIED' ? null : override, capacity: p.capacity, suitability: p.suitability }
  state.siteOvr = null
  state.sel = null
  state.tab = 'shelters'
  render()
}

function stopAdding() {
  state.adding = null
  state.addError = null
  chart.setPick(null)
  render()
}
document.addEventListener('submit', async (e) => {
  const ovr = e.target.closest('[data-ovr-form]')
  const add = e.target.closest('[data-add-form]')
  const bind = e.target.closest('[data-bind-form]')
  const retire = e.target.closest('[data-retire]')
  if (!ovr && !add && !bind && !retire) return
  e.preventDefault()
  if (ovr) return saveOverride(ovr)
  const data = Object.fromEntries(new FormData(e.target))
  if (add) {
    const a = state.adding
    const rec = await registryPost({ op: 'create', kind: a.kind, lon: a.lon, lat: a.lat, ...data, capacity: Number(data.capacity), site: a.site, site_override: a.override }, 'add')
    if (rec) {
      state.adding = null
      state.sel = rec.id
      render()
    }
  }
  if (bind) registryPost({ op: 'bind', ...data, node_id: Number(data.node_id) }, 'bind')
  if (retire) {
    const rec = await registryPost({ op: 'retire', id: retire.dataset.retire, reason: data.reason }, `retire:${retire.dataset.retire}`)
    if (rec) {
      state.sel = null
      render()
    }
  }
})
document.addEventListener('change', async (e) => {
  const box = e.target.closest('[data-layer]')
  if (!box) return
  await chart.setOverlay(box.dataset.layer, box.checked)
  state.layerTick++
  render()
})

document.addEventListener('click', (e) => {
  const add = e.target.closest('[data-add]')
  if (add) {
    state.adding = { kind: add.dataset.add }
    state.sel = null
    chart.setPick((ll) => {
      state.adding = { ...state.adding, lon: ll.lng, lat: ll.lat }
      chart.setPick(null)
      render()
    })
    return render()
  }
  if (e.target.closest('[data-add-cancel]')) return stopAdding()
  const full = e.target.closest('[data-chart-full]')
  if (full) {
    const s = shownSeries.list.find((x) => x.id === full.dataset.chartFull)
    if (s) openChartFull(s, { place: shownSeries.place })
    return
  }
  const so = e.target.closest('[data-site-ovr]')
  if (so) {
    state.siteOvr = state.siteOvr === so.dataset.siteOvr ? null : so.dataset.siteOvr
    return render()
  }
  const sa = e.target.closest('[data-site-approve]')
  if (sa) return approveSite(sa.dataset.siteApprove, sa.closest('.site')?.querySelector('[name=site_reason]')?.value || null)
  const sf = e.target.closest('[data-site-focus]')
  if (sf) {
    const f = (state.sites?.features || []).find((x) => x.properties.id === sf.dataset.siteFocus)
    if (f) chart.map.flyTo({ center: f.geometry.coordinates, zoom: Math.max(chart.map.getZoom(), 15) })
    return
  }
  const rv = e.target.closest('[data-reveal]')
  if (rv) {
    state.reveal = state.reveal === rv.dataset.reveal ? null : rv.dataset.reveal
    clearTimeout(state.revealTimer)
    if (state.reveal) state.revealTimer = setTimeout(() => { state.reveal = null; render() }, 15000) // phones stay masked on the projector
    return render()
  }
  const bg = e.target.closest('[data-bg]')
  if (bg) {
    chart.setBackground(bg.dataset.bg).then(() => { state.layerTick++; render() })
    return
  }
  const ovr = e.target.closest('[data-ovr]')
  if (ovr) {
    state.ovrOpen = ovr.dataset.ovr
    state.decisionError = null
    return render()
  }
  if (e.target.closest('[data-ovr-cancel]')) {
    state.ovrOpen = null
    return render()
  }
  const act = e.target.closest('[data-act]')
  if (act) return decide(act)
  const escBtn = e.target.closest('[data-esc]')
  if (escBtn) return decideEscalation(escBtn)
  const tab = e.target.closest('[data-tab]')
  if (tab) return setTab(tab.dataset.tab)
  if (e.target.closest('[data-back]')) {
    state.sel = null
    render()
    return document.querySelector('.rail').scrollTop = 0
  }
  const s = e.target.closest('.rail [data-sel]')
  if (s) select(s.dataset.sel)
})
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && state.adding) return stopAdding()
  if (e.key === 'Escape' && state.sel) {
    state.sel = null
    return render()
  }
  if ((e.key === 'ArrowRight' || e.key === 'ArrowLeft') && e.target.matches?.('[role="tab"]')) {
    const order = TABS
    const i = order.indexOf(e.target.dataset.tab) + (e.key === 'ArrowRight' ? 1 : -1)
    return setTab(order[(i + order.length) % order.length], true)
  }
  if ((e.key === 'Enter' || e.key === ' ') && e.target.matches?.('.row-s, .row-r, .nrow[data-sel]')) {
    e.preventDefault()
    select(e.target.dataset.sel)
  }
})

if (matchMedia('(max-width: 900px)').matches) $('key').open = false // the key would cover the small map
await session() // AUTH-1: returns at once unless CASSINI_AUTH=1
chart = createChart($('map'), { onSelect: select, onSite: () => setTab('sites') })
if (import.meta.env.DEV) window.__map = chart.map // debugging hook for Playwright; absent from builds
initSplit(document.querySelector('.console'), document.querySelector('.split'))
// MapLibre only tracks window resizes; the divider resizes its container too.
new ResizeObserver(() => chart.map.resize()).observe($('map'))

// The location checks need the basemap (water, roads) and the terrain grid; loaded once, then every render reuses them.
async function loadContext() {
  const [b, t] = await Promise.all([getJson('/basemap/galati.geojson').catch(() => null), getJson('/terrain/terrain.json').catch(() => null)])
  let terrain = null
  if (t) {
    const buf = await fetch('/terrain/elev.bin').then((r) => (r.ok ? r.arrayBuffer() : null)).catch(() => null)
    if (buf) terrain = { ...t, grid: new Int16Array(buf) }
  }
  state.ctx = buildContext(b, terrain)
  render()
}
loadContext()
setTimeout(() => { state.layerTick++; render() }, 1500) // layer availability arrives asynchronously
poll()
