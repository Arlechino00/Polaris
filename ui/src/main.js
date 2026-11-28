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
import { decisionCards, maintenance, minutesBetween, shelterRows, unassignedRows } from './rail.js'
import { dtg, esc, hm, local, truthOf } from './fmt.js'

const POLL_MS = 2000
const IFACE3 = ['places', 'assignment', 'routes', 'blocks', 'hazard']
const TRUTH_ORDER = ['LIVE HW', 'REAL DATA', 'REPLAY', 'SCENARIO', 'SIMULATED', 'STUB']
const $ = (id) => document.getElementById(id)

const state = { files: null, manifest: null, events: [], decisions: [], ellipse: null, source: null, lastOk: 0, error: null, sel: null, pending: null, decisionError: null }

async function getJson(url) {
  const r = await fetch(url, { cache: 'no-store' })
  if (!r.ok) throw new Error(`${url} answered ${r.status}`)
  return r.json()
}
async function getLines(url) {
  const r = await fetch(url, { cache: 'no-store' })
  if (!r.ok) return []
  return (await r.text()).split('\n').flatMap((l) => {
    try {
      return l.trim() ? [JSON.parse(l)] : []
    } catch {
      return [] // half-written last line; it lands on the next poll
    }
  })
}

async function poll() {
  try {
    const man = await getJson('/iface3/manifest.json')
    if (!state.files || man.generated_at !== state.manifest?.generated_at) {
      const got = await Promise.all(IFACE3.map((n) => getJson(`/iface3/${n}.${n === 'assignment' ? 'json' : 'geojson'}`)))
      state.files = Object.fromEntries(IFACE3.map((n, i) => [n, got[i]]))
      state.manifest = man
    }
    ;[state.events, state.decisions, state.ellipse] = await Promise.all([
      getLines('/iface2/events.jsonl'),
      getLines('/ui/decisions.jsonl'),
      getJson('/ui/alert_ellipse.json').catch(() => null),
    ])
    state.source ||= await getJson('/api/source').catch(() => null)
    state.lastOk = Date.now()
    state.error = null
  } catch (e) {
    state.error = e.message
  }
  render()
  setTimeout(poll, POLL_MS)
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
  return {
    places, byId, flowsTo, lastDecision, lastRx, staleMin,
    assignment: f.assignment,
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
  return [...vals].map((v) => `<span class="tg">${esc(v)}</span>`).join(' ') || '<span class="tg">–</span>'
}

function keyHtml() {
  const f = state.files
  const walk = String(state.manifest.walk_model || '')
  return `<summary class="lbl">Line form</summary>
  <div class="row"><svg width="34" height="10"><path d="M0 5H34" stroke="#12324A" stroke-width="3"/></svg>Live · route clear</div>
  <div class="row"><svg width="34" height="10"><path d="M0 5H34" stroke="#12324A" stroke-width="3" stroke-dasharray="7 5"/></svg>Estimated · unsure</div>
  <div class="row"><i class="hk"></i>Stale</div>
  <div class="row"><svg width="34" height="12"><path d="M0 6H34" stroke="#12324A" stroke-width="3"/><path d="M13 0L21 12" stroke="#C8102E" stroke-width="4"/></svg>Unusable · blocked</div>
  <div class="row"><svg width="34" height="10"><path d="M1 5H33" stroke="#B0257D" stroke-width="3"/></svg>Cordon · alert</div>
  <div class="layers">
    <div class="row">Shelters ${layerLabel(f.places)}</div>
    <div class="row">Routes ${layerLabel(f.routes, ['source', 'label'])}</div>
    <div class="row">Cordon ${layerLabel(f.hazard)}</div>
    ${walk ? `<div class="row">Walk times <span class="tg">${walk.includes('STUB') ? 'STUB' : 'REAL DATA'}</span></div>` : ''}
    <div class="row">Basemap <span class="tg">REAL DATA</span></div>
    <p class="credit">Basemap © OpenStreetMap contributors</p>
  </div>`
}

function auditHtml() {
  const e = state.ellipse
  if (!e) return '<span class="lbl">Galileo alert audit</span><span class="pending">Not computed yet for this cordon. No alert is sent from this console.</span>'
  return `<span class="lbl">Galileo alert audit</span>
    <svg width="30" height="16" aria-hidden="true"><ellipse cx="15" cy="8" rx="13" ry="6" fill="none" stroke="#B0257D" stroke-width="1.5"/></svg>
    <span>Alert ellipse <b>${esc(e.ellipse_km2)} km²</b> for a <b>${esc(e.cordon_km2)} km²</b> cordon${e.cordon_km2 > 0 ? ` (+${Math.round((e.ellipse_km2 / e.cordon_km2 - 1) * 100)} % area)` : ''} · <b>${esc(e.pop_alerted_outside)}</b> residents alerted outside · <b>${esc(e.blocks_missed)}</b> blocks missed</span>
    ${e.label ? `<span class="tg">${esc(e.label)}</span>` : ''}`
}

let chart
let lastKey = ''

function render() {
  renderFeed()
  if (!state.files) return
  const key = JSON.stringify([state.manifest.generated_at, state.events.length, state.decisions.length, state.ellipse?.generated_at, state.sel, state.pending, state.decisionError])
  if (key === lastKey) return
  lastKey = key

  const focusKey = document.activeElement?.dataset?.k
  const v = viewModel()
  const hz = state.files.hazard.features?.[0]?.properties
  const what = hz?.source ? hz.source[0].toUpperCase() + hz.source.slice(1) : 'No active cordon'
  $('title').textContent = `Galați · ${what}`
  $('incident').textContent = hz ? `Officer console · issued ${dtg(hz.issued_at)} (${hm(hz.issued_at)} local)` : 'Officer console'
  const truths = truthLabels()
  const scn = $('scn')
  scn.hidden = !truths.includes('SCENARIO')
  scn.innerHTML = '<span class="tg on">SCENARIO</span>All figures fictional'
  $('truth-tags').innerHTML = truths.map((t) => `<span class="tg on">${esc(t)}</span>`).join('')
  $('key').innerHTML = keyHtml()
  $('audit').innerHTML = auditHtml()

  const d = decisionCards(v)
  $('decide').innerHTML = d.html
  $('decide-count').textContent = d.waiting ? `${d.waiting} waiting` : ''
  $('shelter-key').innerHTML = '<span style="white-space:nowrap">Staff 0–12 h</span><i class="k o"></i>inside<i class="k a"></i>assigned<i class="k u"></i>unknown'
  $('shelters').innerHTML = shelterRows(v)
  $('shelters').classList.toggle('has-sel', !!state.sel)
  $('unassigned').innerHTML = unassignedRows(v)
  const m = maintenance(v)
  $('maint').innerHTML = m.html
  $('maint-count').textContent = m.count ? `${m.count} ${m.count === 1 ? 'item' : 'items'}` : ''

  const assigned = new Set(state.files.assignment.flows.filter((x) => x.place).map((x) => x.block))
  const related = new Set((v.flowsTo[state.sel] || []).map((x) => x.block))
  chart.update({ ...state.files, ellipse: state.ellipse, assigned, related, sel: state.sel }).then(() => {
    if (focusKey) document.querySelector(`[data-k="${CSS.escape(focusKey)}"]`)?.focus()
  })
}

function renderFeed() {
  const el = $('feed')
  if (!state.manifest) {
    el.textContent = state.error ? `Engine output not found: ${state.error}` : 'Loading engine output…'
    el.classList.toggle('bad', !!state.error)
    return
  }
  const src = state.source?.iface3?.endsWith('sample') ? 'committed sample' : 'local engine'
  el.classList.toggle('bad', !!state.error)
  const g = state.manifest.generated_at
  const clock = `<span class="clock"><b>${dtg(g)}</b><small>${local(g)}</small></span>`
  el.innerHTML = state.error
    ? `<span class="fl">Engine unreachable<br>showing data from</span>${clock}`
    : `<span class="fl">Offline · ${esc(src)}<br>data time</span>${clock}`
}

function select(id) {
  state.sel = state.sel === id ? null : id
  render()
  if (state.sel) chart.focus(state.sel, state.files.places)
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
    state.decisionError = { place, msg: `Not logged: ${e.message}. Check that the console server is running, then try again.` }
  }
  state.pending = null
  render()
}

document.addEventListener('click', (e) => {
  const act = e.target.closest('[data-act]')
  if (act) return decide(act)
  const s = e.target.closest('.rail [data-sel]')
  if (s) select(s.dataset.sel)
})
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && state.sel) return select(state.sel)
  if ((e.key === 'Enter' || e.key === ' ') && e.target.matches?.('.row-s')) {
    e.preventDefault()
    select(e.target.dataset.sel)
  }
})

if (matchMedia('(max-width: 900px)').matches) $('key').open = false // the key would cover the small map
chart = createChart($('map'), { onSelect: select })
poll()
