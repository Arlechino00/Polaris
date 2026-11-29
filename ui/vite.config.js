// Local server for the officer console. Serves a fixed list of engine and node files from the
// repo's data/ folder, and appends officer decisions to data/ui/decisions.jsonl.
// Runs on the officer's laptop only (127.0.0.1); nothing is sent anywhere else.
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import { buildContext, checkPlace } from './src/checks.js'
import { authMiddleware } from './server/auth.mjs'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const env = (k, d) => path.resolve(ROOT, process.env[k] || d)

// The live engine output if it exists, else the committed IFACE-3 sample.
function iface3Dir() {
  const live = env('CASSINI_OUT', 'data/out')
  return fs.existsSync(path.join(live, 'manifest.json')) ? live : path.join(ROOT, 'data/out/sample')
}
function eventsFile() {
  const live = env('CASSINI_EVENTS', 'data/build/node_events.jsonl')
  return fs.existsSync(live) ? live : path.join(ROOT, 'data/node_events.sample.jsonl')
}
// Officer escalations (NODES-1 #15): the gateway writes the queue and officer.py its decisions;
// the console writes its own decisions file, so every file keeps one writer. Live files pair with
// live files, samples with samples.
function escalationFiles() {
  const live = env('CASSINI_ESCALATIONS', 'data/build/escalations.jsonl')
  if (fs.existsSync(live)) return { queue: live, officer: env('CASSINI_OFFICER_DECISIONS', 'data/build/officer_decisions.jsonl') }
  return { queue: path.join(ROOT, 'data/escalations.sample.jsonl'), officer: path.join(ROOT, 'data/officer_decisions.sample.jsonl') }
}
// The gateway's second opinion on each assessed event (MODELS-VIS-1), joined to escalations on id.
function secondOpinionsFile() {
  const live = env('CASSINI_SECOND_OPINIONS', 'data/build/second_opinions.jsonl')
  return fs.existsSync(live) ? live : path.join(ROOT, 'data/second_opinions.sample.jsonl')
}
const UI_DIR = path.join(ROOT, 'data/ui')
const DECISIONS = path.join(UI_DIR, 'decisions.jsonl')
const ESC_DECISIONS = path.join(UI_DIR, 'escalation_decisions.jsonl')
const ESC_FINAL = { confirm: 'real_event', fault: 'sensor_fault', dismiss: 'normal' }
// Officer overrides of location checks: a reason code is required, and the override expires after 24 h.
const OVERRIDES = path.join(UI_DIR, 'overrides.jsonl')
const OVR_CODES = new Set(['checked_on_site', 'coordinates_verified', 'no_alternative', 'casualty_collection_point', 'other'])
const OVR_HOURS = 24
// The place register (create, bind, retire). Append-only, Vite is the only writer. Medical posts and every phone
// number live in the restricted file, which a public view never serves.
const REGISTRY = path.join(UI_DIR, 'registry.jsonl')
const RESTRICTED = path.join(UI_DIR, 'registry_restricted.jsonl')
const PHONE = /^\+?[0-9 ]{9,15}$/
const SHELTER_TYPES = new Set(['basement', 'purpose_built', 'underground', 'other'])
let checkCtx = null
function serverChecks(place) {
  checkCtx ||= buildContext(JSON.parse(fs.readFileSync(path.join(ROOT, 'ui/public/basemap/galati.geojson'), 'utf8')), null)
  let cordon = null
  try {
    cordon = JSON.parse(fs.readFileSync(path.join(iface3Dir(), 'hazard.geojson'), 'utf8')).features?.[0]?.geometry || null
  } catch { /* no cordon yet */ }
  let places = []
  try {
    places = JSON.parse(fs.readFileSync(path.join(iface3Dir(), 'places.geojson'), 'utf8')).features.map((f) => ({ id: f.properties.id, lon: f.geometry.coordinates[0], lat: f.geometry.coordinates[1] }))
  } catch { /* none */ }
  places = places.concat(readLines(REGISTRY).filter((r) => r.op === 'create').map((r) => ({ id: r.id, lon: r.data.lon, lat: r.data.lat })))
  return checkPlace(place, { ctx: checkCtx, cordon, places })
}
function nextId(prefix) {
  const n = [...readLines(REGISTRY), ...readLines(RESTRICTED)].filter((r) => r.op === 'create' && r.id.startsWith(prefix)).length + 1
  return `${prefix}${String(n).padStart(4, '0')}`
}
const SITE_OVERRIDES = new Set(['no_drone_available', 'checked_on_site', 'other'])
const clean = (v, n = 80) => String(v ?? '').trim().slice(0, n)
// Medical-tent locations stay out of a public view (PRODUCT.md). The officer console is the coordinator build.
const PUBLIC_VIEW = process.env.CASSINI_VIEW === 'public'

const IFACE3 = new Set(['manifest.json', 'places.geojson', 'assignment.json', 'routes.geojson', 'blocks.geojson', 'hazard.geojson', 'sites.geojson', 'corridors.geojson', 'drone_track.jsonl'])
// SITE-1 candidates and CORRIDOR-1 lines are optional: a missing file is an empty layer, not an error.
const OPTIONAL = new Set(['sites.geojson', 'corridors.geojson', 'drone_track.jsonl'])
// A medical-post candidate is as sensitive as a medical post: dropped when visibility is officer OR kind is medpoint.
function stripSites(text) {
  const fc = JSON.parse(text)
  fc.features = (fc.features || []).filter((f) => f.properties?.visibility !== 'officer' && f.properties?.kind !== 'medpoint')
  return JSON.stringify(fc)
}
const NO_FEATURES = JSON.stringify({ type: 'FeatureCollection', features: [] })

function send(res, code, body, type = 'application/json') {
  res.statusCode = code
  res.setHeader('Content-Type', type)
  res.setHeader('Cache-Control', 'no-store')
  res.end(body)
}

function readOr404(res, file, transform) {
  fs.readFile(file, 'utf8', (err, text) => {
    if (err) return send(res, 404, JSON.stringify({ error: 'not found', file: path.relative(ROOT, file) }))
    send(res, 200, transform ? transform(text) : text, file.endsWith('l') ? 'application/x-ndjson' : 'application/json')
  })
}

function stripTents(text) {
  const fc = JSON.parse(text)
  fc.features = fc.features.filter((f) => f.properties?.kind !== 'medical_tent')
  return JSON.stringify(fc)
}

const ACTIONS = new Set(['approve', 'hold'])

function appendDecision(req, res) {
  let body = ''
  req.on('data', (c) => {
    body += c
    if (body.length > 4096) req.destroy()
  })
  req.on('end', () => {
    let d
    try {
      d = JSON.parse(body)
    } catch {
      return send(res, 400, JSON.stringify({ error: 'body is not JSON' }))
    }
    if (!ACTIONS.has(d.action) || typeof d.place !== 'string' || !/^[A-Za-z0-9_-]{1,32}$/.test(d.place)) {
      return send(res, 400, JSON.stringify({ error: 'need action approve|hold and a place id' }))
    }
    const rec = {
      ts: new Date().toISOString(),
      place: d.place,
      action: d.action,
      request_reason: String(d.request_reason ?? '').slice(0, 200),
      engine_generated_at: String(d.engine_generated_at ?? '').slice(0, 40),
      decided_by: req.user?.username || 'officer',
      layer: 'human',
    }
    fs.mkdirSync(UI_DIR, { recursive: true })
    fs.appendFile(DECISIONS, JSON.stringify(rec) + '\n', (err) =>
      err ? send(res, 500, JSON.stringify({ error: 'could not write the decision log' })) : send(res, 200, JSON.stringify(rec)),
    )
  })
}

function readLines(file) {
  if (!fs.existsSync(file)) return []
  return fs.readFileSync(file, 'utf8').split('\n').flatMap((l) => {
    try {
      return l.trim() ? [JSON.parse(l)] : []
    } catch {
      return [] // a half-written last line
    }
  })
}

function readBody(req, res, then) {
  let body = ''
  req.on('data', (c) => {
    body += c
    if (body.length > 16384) req.destroy()
  })
  req.on('end', () => {
    try {
      then(JSON.parse(body))
    } catch {
      send(res, 400, JSON.stringify({ error: 'body is not JSON' }))
    }
  })
}

// Same record shape as nodes/gateway/escalation.py, written to the console's own file.
function appendEscalationDecision(req, res) {
  readBody(req, res, (d) => {
    if (!ESC_FINAL[d.decision] || typeof d.id !== 'string' || d.id.length > 120) {
      return send(res, 400, JSON.stringify({ error: 'need an escalation id and decision confirm|fault|dismiss' }))
    }
    const { queue, officer } = escalationFiles()
    const entry = readLines(queue).filter((e) => e.id === d.id).pop() // updates share an id: the latest line wins
    if (!entry) return send(res, 404, JSON.stringify({ error: `no escalation ${d.id}` }))
    if ([...readLines(officer), ...readLines(ESC_DECISIONS)].some((x) => x.id === d.id)) {
      return send(res, 409, JSON.stringify({ error: `${d.id} is already decided` }))
    }
    const assess = entry.event?.assess || {}
    const rec = {
      id: d.id,
      decision: d.decision,
      final_label: ESC_FINAL[d.decision],
      overruled: assess.label !== ESC_FINAL[d.decision],
      assess,
      officer: req.user?.display || 'ISU duty officer (console)', // the signed-in user when CASSINI_AUTH=1
      note: String(d.note ?? '').slice(0, 200),
      ts: new Date().toISOString(),
    }
    fs.mkdirSync(UI_DIR, { recursive: true })
    fs.appendFile(ESC_DECISIONS, JSON.stringify(rec) + '\n', (err) =>
      err ? send(res, 500, JSON.stringify({ error: 'could not write the escalation log' })) : send(res, 200, JSON.stringify(rec)),
    )
  })
}

function appendOverride(req, res) {
  readBody(req, res, (d) => {
    const text = String(d.text ?? '').trim().slice(0, 200)
    if (typeof d.place !== 'string' || !/^[A-Za-z0-9_-]{1,32}$/.test(d.place) || !/^L[1-8]$/.test(d.rule) || !OVR_CODES.has(d.code)) {
      return send(res, 400, JSON.stringify({ error: 'need a place id, a rule L1-L8 and a reason code' }))
    }
    if (d.code === 'other' && text.length < 3) return send(res, 400, JSON.stringify({ error: 'write the reason when you choose Other' }))
    const now = new Date()
    const rec = {
      ts: now.toISOString(),
      place: d.place,
      rule: d.rule,
      code: d.code,
      reason: text,
      officer: req.user?.display || 'ISU duty officer (console)', // the signed-in user when CASSINI_AUTH=1
      expires: new Date(now.getTime() + OVR_HOURS * 3600e3).toISOString(),
      layer: 'human',
    }
    fs.mkdirSync(UI_DIR, { recursive: true })
    fs.appendFile(OVERRIDES, JSON.stringify(rec) + '\n', (err) =>
      err ? send(res, 500, JSON.stringify({ error: 'could not write the override log' })) : send(res, 200, JSON.stringify(rec)),
    )
  })
}

function appendRegistry(req, res) {
  readBody(req, res, (d) => {
    const by = req.user?.display || clean(d.by, 60) || 'not recorded' // with CASSINI_AUTH=1 the signed-in user, not a typed name
    const now = new Date().toISOString()
    const bad = (msg, code = 400) => send(res, code, JSON.stringify({ error: msg }))
    const write = (file, rec) => fs.appendFileSync(file, JSON.stringify(rec) + '\n')
    fs.mkdirSync(UI_DIR, { recursive: true })
    if (d.op === 'create' && (d.kind === 'shelter' || d.kind === 'medical_tent')) {
      if (d.kind === 'medical_tent' && PUBLIC_VIEW) return bad('medical posts are coordinator only', 403)
      const lon = Number(d.lon)
      const lat = Number(d.lat)
      const name = clean(d.name)
      const cap = Number(d.capacity)
      if (!name || !Number.isFinite(lon) || !Number.isFinite(lat)) return bad('need a name and a pin')
      if (!Number.isInteger(cap) || cap < 1 || cap > 5000) return bad(d.kind === 'shelter' ? 'capacity must be a whole number from 1 to 5000' : 'stretcher places must be a whole number from 1 to 5000')
      if (!PHONE.test(clean(d.phone, 20))) return bad('give an on-site phone: digits, spaces and an optional +, 9 to 15 long')
      const findings = serverChecks({ id: 'NEW', kind: d.kind, lon, lat })
      const blocked = findings.find((x) => x.rule === 'L1' || x.rule === 'L2' || (d.kind === 'medical_tent' && x.rule === 'L3' && d.function !== 'ccp'))
      if (blocked) return bad(blocked.text, 409)
      const id = nextId(d.kind === 'shelter' ? 'P-' : 'T-')
      const extra = d.kind === 'shelter'
        ? { type: SHELTER_TYPES.has(d.type) ? d.type : null, area_m2: Number(d.area_m2) || null, exits: Number(d.exits) || null, hours: clean(d.hours, 40) || null,
            last_inspection: clean(d.last_inspection, 10) || null, step_free: d.step_free === true || d.step_free === 'yes' ? true : d.step_free === 'no' ? false : null, power: clean(d.power, 20) || null }
        : { function: d.function === 'ccp' ? 'ccp' : 'post', ambulance_access: clean(d.ambulance_access, 60) || null }
      const rec = { ts: now, op: 'create', id, kind: d.kind, by, label: 'OFFICER ENTRY', verified: false, data: { name, lon, lat, capacity: cap, ...extra }, findings: findings.map((x) => x.rule) }
      // approved from a SITE-1 candidate: keep the link, and the reason when it was approved before the drone check (SITE-2)
      if (typeof d.site === 'string' && /^C-[0-9]{3}$/.test(d.site)) {
        rec.site = d.site
        if (SITE_OVERRIDES.has(d.site_override)) rec.site_override = d.site_override
      }
      const contact = { ts: now, op: 'contact', id, by, phone: clean(d.phone, 20), keyholder: clean(d.keyholder, 60) || null, phone2: PHONE.test(clean(d.phone2, 20)) ? clean(d.phone2, 20) : null }
      if (d.kind === 'medical_tent') write(RESTRICTED, rec)
      else write(REGISTRY, rec)
      write(RESTRICTED, contact)
      return send(res, 200, JSON.stringify({ ...rec, findings }))
    }
    if (d.op === 'bind') {
      const nodeId = Number(d.node_id)
      if (!Number.isInteger(nodeId) || nodeId < 1 || nodeId > 65535) return bad('node id must be a whole number')
      if (typeof d.place !== 'string' || !/^[A-Za-z0-9_-]{1,32}$/.test(d.place)) return bad('choose the shelter this node is in')
      if (!knownPlaces().has(d.place)) return bad(`${d.place} is not a current place: choose one from the list`, 409) // a bind to nowhere would hide the node's alarms
      const rec = { ts: now, op: 'bind', id: `N-${nodeId}`, node_id: nodeId, place: d.place, by, installer: clean(d.installer, 60) || by }
      write(REGISTRY, rec)
      return send(res, 200, JSON.stringify(rec))
    }
    if (d.op === 'retire') {
      if (typeof d.id !== 'string' || !/^[PTN]-[0-9]{1,6}$/.test(d.id)) return bad('only officer-added places and nodes can be retired')
      if (clean(d.reason, 200).length < 3) return bad('write why it is retired')
      const rec = { ts: now, op: 'retire', id: d.id, by, reason: clean(d.reason, 200) }
      write(d.id.startsWith('T-') ? RESTRICTED : REGISTRY, rec)
      return send(res, 200, JSON.stringify(rec))
    }
    return bad('unknown register operation')
  })
}

// Places a node may be bound to: the engine's places plus officer-added ones that are not retired.
function knownPlaces() {
  const ids = new Set()
  try {
    for (const f of JSON.parse(fs.readFileSync(path.join(iface3Dir(), 'places.geojson'), 'utf8')).features || []) ids.add(f.properties?.id)
  } catch {
    // no engine output yet: only officer-added places count
  }
  for (const r of [...readLines(REGISTRY), ...readLines(RESTRICTED)]) {
    if (r.op === 'create') ids.add(r.id)
    else if (r.op === 'retire') ids.delete(r.id)
  }
  return ids
}

// DNS rebinding: Vite's allowedHosts check runs after plugin middlewares, so the data API and sign-in check
// the Host header themselves. A rebinding page needs a domain name; localhost and IP literals can't be rebound.
const EXTRA_HOSTS = new Set((process.env.CASSINI_HOSTS || '').split(',').map((h) => h.trim().toLowerCase()).filter(Boolean))
function hostOk(host) {
  const h = String(host || '').toLowerCase().replace(/:\d+$/, '')
  return h === 'localhost' || h.endsWith('.localhost') || /^\d{1,3}(\.\d{1,3}){3}$/.test(h) || h.startsWith('[') || EXTRA_HOSTS.has(h)
}

function dataApi(server) {
  server.middlewares.use((req, res, next) => {
    if (!hostOk(req.headers.host)) return send(res, 403, JSON.stringify({ error: 'unknown host; add it to CASSINI_HOSTS' }))
    // With sign-in off no cookie stands in the way, so a write from another site's page is refused here.
    const o = req.headers.origin
    if (o && req.method !== 'GET' && req.method !== 'HEAD') {
      let same = false
      try {
        same = new URL(o).host === req.headers.host
      } catch {
        // "null" or garbage: not this console's page
      }
      if (!same) return send(res, 403, JSON.stringify({ error: 'cross-site request refused' }))
    }
    next()
  })
  server.middlewares.use(authMiddleware()) // AUTH-1: sign-in and roles when CASSINI_AUTH=1, else a no-op
  server.middlewares.use((req, res, next) => {
    const url = new URL(req.url, 'http://local')
    const p = url.pathname
    if (p.startsWith('/iface3/')) {
      const name = p.slice('/iface3/'.length)
      if (!IFACE3.has(name)) return send(res, 404, JSON.stringify({ error: 'unknown file' }))
      const hide = PUBLIC_VIEW || req.hideTents
      let file = path.join(iface3Dir(), name)
      // the committed DRONE-TRACK-1 sample is drone_track.sample.jsonl; use it when no producer has written the live file
      if (name === 'drone_track.jsonl' && !fs.existsSync(file)) {
        file = path.join(iface3Dir(), 'drone_track.sample.jsonl')
        res.setHeader('X-Track', 'sample') // a committed sample is never live, whatever its timestamps say
      }
      const empty = name.endsWith('.jsonl') ? ['', 'application/x-ndjson'] : [NO_FEATURES]
      if (OPTIONAL.has(name) && !fs.existsSync(file)) return send(res, 200, ...empty)
      if (hide && name === 'drone_track.jsonl') return send(res, 200, ...empty) // the drone flies to medical-post candidates: officers only
      if (hide && name === 'corridors.geojson') return send(res, 200, NO_FEATURES) // corridors lead to medical points: officers and couriers only
      return readOr404(res, file, hide ? { 'places.geojson': stripTents, 'sites.geojson': stripSites }[name] : null)
    }
    if (p === '/iface2/events.jsonl') return readOr404(res, eventsFile())
    if (p === '/ui/alert_ellipse.json') {
      const f = path.join(UI_DIR, 'alert_ellipse.json')
      return fs.existsSync(f) ? readOr404(res, f) : send(res, 200, 'null') // not computed yet
    }
    if (p === '/ui/decisions.jsonl') {
      return fs.existsSync(DECISIONS) ? readOr404(res, DECISIONS) : send(res, 200, '', 'application/x-ndjson')
    }
    if (p === '/api/decision' && req.method === 'POST') return appendDecision(req, res)
    if (p === '/api/escalation' && req.method === 'POST') return appendEscalationDecision(req, res)
    if (p === '/api/override' && req.method === 'POST') return appendOverride(req, res)
    if (p === '/api/registry' && req.method === 'POST') return appendRegistry(req, res)
    if (p === '/ui/registry.jsonl') return fs.existsSync(REGISTRY) ? readOr404(res, REGISTRY) : send(res, 200, '', 'application/x-ndjson')
    if (p === '/ui/registry_restricted.jsonl') {
      if (PUBLIC_VIEW || req.hideTents) return send(res, 404, JSON.stringify({ error: 'not available in this view' }))
      return fs.existsSync(RESTRICTED) ? readOr404(res, RESTRICTED) : send(res, 200, '', 'application/x-ndjson')
    }
    if (p === '/ui/overrides.jsonl') return fs.existsSync(OVERRIDES) ? readOr404(res, OVERRIDES) : send(res, 200, '', 'application/x-ndjson')
    if (p === '/iface2/escalations.jsonl' || p === '/iface2/officer_decisions.jsonl' || p === '/ui/escalation_decisions.jsonl') {
      const f = p === '/ui/escalation_decisions.jsonl' ? ESC_DECISIONS : escalationFiles()[p.includes('officer') ? 'officer' : 'queue']
      return fs.existsSync(f) ? readOr404(res, f) : send(res, 200, '', 'application/x-ndjson') // nothing escalated yet
    }
    if (p === '/iface2/second_opinions.jsonl') {
      const f = secondOpinionsFile()
      return fs.existsSync(f) ? readOr404(res, f) : send(res, 200, '', 'application/x-ndjson')
    }
    if (p === '/api/source') {
      return send(res, 200, JSON.stringify({
        iface3: path.relative(ROOT, iface3Dir()),
        events: path.relative(ROOT, eventsFile()),
        escalations: path.relative(ROOT, escalationFiles().queue),
        view: PUBLIC_VIEW || req.hideTents ? 'public' : 'coordinator',
        offline: process.env.CASSINI_OFFLINE === '1', // no rain radar: the console then makes no external request at all
      }))
    }
    next()
  })
}

export default defineConfig({
  plugins: [{ name: 'cassini-data', configureServer: dataApi, configurePreviewServer: dataApi }],
  // maplibre-gl 6 loads its worker by a URL relative to its own module; pre-bundling breaks that URL.
  optimizeDeps: { exclude: ['maplibre-gl'] },
  server: { host: '127.0.0.1', port: 5173 },
  preview: { host: '127.0.0.1', port: 4173 },
})
