// Local server for the officer console. Serves a fixed list of engine and node files from the
// repo's data/ folder, and appends officer decisions to data/ui/decisions.jsonl.
// Runs on the officer's laptop only (127.0.0.1); nothing is sent anywhere else.
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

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
const UI_DIR = path.join(ROOT, 'data/ui')
const DECISIONS = path.join(UI_DIR, 'decisions.jsonl')
const ESC_DECISIONS = path.join(UI_DIR, 'escalation_decisions.jsonl')
const ESC_FINAL = { confirm: 'real_event', fault: 'sensor_fault', dismiss: 'normal' }
// Officer overrides of location checks: a reason code is required, and the override expires after 24 h.
const OVERRIDES = path.join(UI_DIR, 'overrides.jsonl')
const OVR_CODES = new Set(['checked_on_site', 'coordinates_verified', 'no_alternative', 'casualty_collection_point', 'other'])
const OVR_HOURS = 24
// Medical-tent locations stay out of a public view (PRODUCT.md). The officer console is the coordinator build.
const PUBLIC_VIEW = process.env.CASSINI_VIEW === 'public'

const IFACE3 = new Set(['manifest.json', 'places.geojson', 'assignment.json', 'routes.geojson', 'blocks.geojson', 'hazard.geojson'])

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
      decided_by: 'officer',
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
    if (body.length > 4096) req.destroy()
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
    const entry = readLines(queue).find((e) => e.id === d.id)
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
      officer: 'ISU duty officer (console)',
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
      officer: 'ISU duty officer (console)',
      expires: new Date(now.getTime() + OVR_HOURS * 3600e3).toISOString(),
      layer: 'human',
    }
    fs.mkdirSync(UI_DIR, { recursive: true })
    fs.appendFile(OVERRIDES, JSON.stringify(rec) + '\n', (err) =>
      err ? send(res, 500, JSON.stringify({ error: 'could not write the override log' })) : send(res, 200, JSON.stringify(rec)),
    )
  })
}

function dataApi(server) {
  server.middlewares.use((req, res, next) => {
    const url = new URL(req.url, 'http://local')
    const p = url.pathname
    if (p.startsWith('/iface3/')) {
      const name = p.slice('/iface3/'.length)
      if (!IFACE3.has(name)) return send(res, 404, JSON.stringify({ error: 'unknown file' }))
      return readOr404(res, path.join(iface3Dir(), name), PUBLIC_VIEW && name === 'places.geojson' ? stripTents : null)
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
    if (p === '/ui/overrides.jsonl') return fs.existsSync(OVERRIDES) ? readOr404(res, OVERRIDES) : send(res, 200, '', 'application/x-ndjson')
    if (p === '/iface2/escalations.jsonl' || p === '/iface2/officer_decisions.jsonl' || p === '/ui/escalation_decisions.jsonl') {
      const f = p === '/ui/escalation_decisions.jsonl' ? ESC_DECISIONS : escalationFiles()[p.includes('officer') ? 'officer' : 'queue']
      return fs.existsSync(f) ? readOr404(res, f) : send(res, 200, '', 'application/x-ndjson') // nothing escalated yet
    }
    if (p === '/api/source') {
      return send(res, 200, JSON.stringify({
        iface3: path.relative(ROOT, iface3Dir()),
        events: path.relative(ROOT, eventsFile()),
        escalations: path.relative(ROOT, escalationFiles().queue),
        view: PUBLIC_VIEW ? 'public' : 'coordinator',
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
