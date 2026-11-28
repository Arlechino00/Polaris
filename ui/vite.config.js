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
const UI_DIR = path.join(ROOT, 'data/ui')
const DECISIONS = path.join(UI_DIR, 'decisions.jsonl')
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
    if (p === '/api/source') {
      return send(res, 200, JSON.stringify({
        iface3: path.relative(ROOT, iface3Dir()),
        events: path.relative(ROOT, eventsFile()),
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
