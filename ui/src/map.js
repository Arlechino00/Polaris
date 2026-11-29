// The chart: an offline MapLibre map with an OSM basemap from ui/public/basemap and the engine layers.
// Labels and markers are DOM elements, so they use the bundled fonts and need no glyph server.
import * as maplibregl from 'maplibre-gl'
import { dtg, esc, hm, margin } from './fmt.js'
import { createDrone } from './drone.js'

const INK = '#12324A'
const MAG = '#B0257D'
const SEPIA = '#8A5A2B' // contours and their figures
const COND = '"Barlow Condensed", "Arial Narrow", Arial, sans-serif'
const EMPTY = { type: 'FeatureCollection', features: [] }

// A map image drawn at 2x for sharp patterns on retina screens; `url` is the same tile for the map key swatch.
function tile(w, fill, draw, h = w) {
  const c = Object.assign(document.createElement('canvas'), { width: w * 2, height: h * 2 })
  const g = c.getContext('2d')
  g.scale(2, 2)
  if (fill) {
    g.fillStyle = fill
    g.fillRect(0, 0, w, h)
  }
  draw?.(g, w, h)
  return { img: g.getImageData(0, 0, w * 2, h * 2), url: c.toDataURL() }
}
const dots = (color, r, at) => (g) => {
  g.fillStyle = color
  for (const [x, y] of at) { g.beginPath(); g.arc(x, y, r, 0, 7); g.fill() }
}
const strokes = (color, width, segs) => (g) => {
  g.strokeStyle = color
  g.lineWidth = width
  g.beginPath()
  for (const [x1, y1, x2, y2] of segs) { g.moveTo(x1, y1); g.lineTo(x2, y2) }
  g.stroke()
}
// A contour height figure with a land-coloured halo that breaks the line under it.
function figure(text, bold) {
  const font = `${bold ? 700 : 600} ${bold ? 13 : 12}px ${COND}`
  const m = document.createElement('canvas').getContext('2d')
  m.font = font
  const w = Math.ceil(m.measureText(text).width) + 6
  return tile(w, null, (g) => {
    g.font = font
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    g.lineJoin = 'round'
    g.lineWidth = 3
    g.strokeStyle = '#ECE8DE'
    g.strokeText(text, w / 2, 8.5)
    g.fillStyle = SEPIA
    g.fillText(text, w / 2, 8.5)
  }, 16)
}
// Land cover on the Terrain background (kinds from ui/tools/build_landcover.py; sand and `other` stay unpainted).
const COVER = [
  { id: 'forest', name: 'Woods', kinds: ['forest'], size: 8, tile: tile(8, '#B6D5B0', dots('#456F46', 0.85, [[2, 2], [6, 6]])) },
  { id: 'scrub', name: 'Scrub', kinds: ['scrub'], size: 12, tile: tile(12, '#CDDFBC', dots('#618658', 0.8, [[3, 3], [9, 9]])) },
  { id: 'park', name: 'Park · grass', kinds: ['park', 'grass'], size: 8, tile: tile(8, '#D8E8C5') },
  { id: 'wetland', name: 'Wetland · reeds', kinds: ['wetland'], size: 12, tile: tile(12, '#C1E2E6', strokes('rgba(18,50,74,.5)', 1, [[1, 3.5, 5.5, 3.5], [7, 9.5, 11.5, 9.5]])) },
  { id: 'farm', name: 'Farmland · orchards', kinds: ['farmland', 'orchard', 'vineyard'], size: 8, tile: tile(8, '#EBE6C4') },
  { id: 'cemetery', name: 'Cemetery', kinds: ['cemetery'], size: 10, tile: tile(10, '#C9DECF', strokes('rgba(18,50,74,.45)', 1, [[5, 2.5, 5, 7.5], [3, 4, 7, 4]])) },
]

const STYLE = {
  version: 8,
  sources: {
    base: { type: 'geojson', data: '/basemap/galati.geojson', attribution: '© OpenStreetMap contributors (ODbL)' },
    // footways, lanes and steps (ui/tools/build_road_attrs.py): walking paths can use them, so the chart draws them too
    ways: { type: 'geojson', data: '/basemap/road_attrs.geojson' },
  },
  layers: [
    { id: 'land', type: 'background', paint: { 'background-color': '#ECE8DE' } },
    { id: 'water', type: 'fill', source: 'base', filter: ['==', ['get', 'kind'], 'water'], paint: { 'fill-color': '#CFE5EE' } },
    { id: 'water-edge', type: 'line', source: 'base', filter: ['==', ['get', 'kind'], 'water'], paint: { 'line-color': 'rgba(18,50,74,.4)', 'line-width': 1 } },
    { id: 'lanes', type: 'line', source: 'ways', minzoom: 13, filter: ['in', ['get', 'highway'], ['literal', ['service', 'living_street', 'pedestrian']]],
      paint: { 'line-color': 'rgba(18,50,74,.13)', 'line-width': ['interpolate', ['linear'], ['zoom'], 13, 0.3, 16, 1.4] } },
    { id: 'footways', type: 'line', source: 'ways', minzoom: 14, filter: ['in', ['get', 'highway'], ['literal', ['footway', 'path', 'track', 'cycleway', 'bridleway']]],
      paint: { 'line-color': 'rgba(18,50,74,.28)', 'line-width': ['interpolate', ['linear'], ['zoom'], 14, 0.6, 17, 1.2], 'line-dasharray': [2, 1.5] } },
    { id: 'minor', type: 'line', source: 'base', filter: ['==', ['get', 'kind'], 'minor'],
      paint: { 'line-color': 'rgba(18,50,74,.16)', 'line-width': ['interpolate', ['linear'], ['zoom'], 12, 0.4, 16, 2] } },
    { id: 'major', type: 'line', source: 'base', filter: ['==', ['get', 'kind'], 'major'],
      paint: { 'line-color': 'rgba(18,50,74,.34)', 'line-width': ['interpolate', ['linear'], ['zoom'], 12, 0.8, 16, 3.5] } },
    // steps as a ladder of short ticks, the map convention, so a route over steps is visible before its flag is read
    { id: 'steps', type: 'line', source: 'ways', minzoom: 14, filter: ['==', ['get', 'highway'], 'steps'],
      paint: { 'line-color': 'rgba(18,50,74,.6)', 'line-width': ['interpolate', ['linear'], ['zoom'], 14, 2, 17, 5], 'line-dasharray': [0.25, 0.35] } },
    { id: 'rail', type: 'line', source: 'base', filter: ['==', ['get', 'kind'], 'rail'],
      paint: { 'line-color': 'rgba(18,50,74,.2)', 'line-width': 0.8, 'line-dasharray': [3, 3] } },
    // the Danube fairway with a hairline tick every kilometre (unlabelled: OSM has no official river-km here)
    { id: 'fairway', type: 'line', source: 'base', filter: ['==', ['get', 'kind'], 'fairway'],
      paint: { 'line-color': 'rgba(18,50,74,.3)', 'line-width': 1, 'line-dasharray': [8, 4] } },
    { id: 'ticks', type: 'line', source: 'base', filter: ['==', ['get', 'kind'], 'tick'], paint: { 'line-color': 'rgba(18,50,74,.55)', 'line-width': 1.2 } },
  ],
}

const DATA_LAYERS = [
  { id: 'blocks', type: 'line', source: 'blocks', paint: { 'line-color': 'rgba(18,50,74,.4)', 'line-width': 1, 'line-dasharray': [2, 2] } },
  { id: 'hazard-fill', type: 'fill', source: 'hazard', paint: { 'fill-color': MAG, 'fill-opacity': 0.07 } },
  { id: 'hazard-line', type: 'line', source: 'hazard', paint: { 'line-color': MAG, 'line-width': 3 } },
  { id: 'ellipse', type: 'line', source: 'ellipse', paint: { 'line-color': MAG, 'line-width': 1.5 } },
  // walking paths from the engine: a plan, so dotted (never a verdict line form)
  { id: 'paths', type: 'line', source: 'paths', layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: { 'line-color': INK, 'line-width': 2.5, 'line-opacity': 0.55, 'line-dasharray': [0.1, 2] } },
  { id: 'paths-sel', type: 'line', source: 'paths', filter: ['==', ['get', 'place'], ''], layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: { 'line-color': INK, 'line-width': 4, 'line-dasharray': [0.1, 1.6] } },
  // supply corridors (CORRIDOR-1): a hollow double line, a planned courier route, never a verdict line form
  { id: 'corridors-case', type: 'line', source: 'corridors', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': INK, 'line-width': 7 } },
  { id: 'corridors', type: 'line', source: 'corridors', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#fff', 'line-width': 3 } },
  { id: 'routes-case', type: 'line', source: 'routes', layout: { 'line-cap': 'round' }, paint: { 'line-color': '#fff', 'line-width': 8 } },
  { id: 'routes-solid', type: 'line', source: 'routes', filter: ['!=', ['get', 'verdict'], 'UNSURE'], layout: { 'line-cap': 'round' },
    paint: { 'line-color': INK, 'line-width': 3.5 } },
  { id: 'routes-dashed', type: 'line', source: 'routes', filter: ['==', ['get', 'verdict'], 'UNSURE'],
    paint: { 'line-color': INK, 'line-width': 3.5, 'line-dasharray': [2.5, 2] } },
  // the routes the selected shelter's people walk stay at full ink while the rest steps back
  { id: 'routes-sel', type: 'line', source: 'routes', filter: ['in', ['get', 'id'], ['literal', []]], layout: { 'line-cap': 'round' },
    paint: { 'line-color': INK, 'line-width': 3.5 } },
]
// Opacity of each data layer at rest and when a shelter is selected (everything else steps back one tone).
const STEP_BACK = [
  ['blocks', 'line-opacity', 1, 0.4], ['hazard-fill', 'fill-opacity', 0.07, 0.03], ['hazard-line', 'line-opacity', 1, 0.45],
  ['ellipse', 'line-opacity', 1, 0.45], ['routes-case', 'line-opacity', 1, 0.5], ['routes-solid', 'line-opacity', 1, 0.4],
  ['routes-dashed', 'line-opacity', 1, 0.4], ['paths', 'line-opacity', 0.55, 0.2], ['corridors-case', 'line-opacity', 1, 0.4],
]

const fc = (features) => ({ type: 'FeatureCollection', features })
const coords = (g) => (g.type === 'Polygon' ? g.coordinates[0] : g.type === 'LineString' ? g.coordinates : [g.coordinates])
const north = (ring) => ring.reduce((a, c) => (c[1] > a[1] ? c : a))
const centre = (ring) => [ring.reduce((s, c) => s + c[0], 0) / ring.length, ring.reduce((s, c) => s + c[1], 0) / ring.length]

function midpoint(line) {
  if (line.length > 2) return line[Math.floor(line.length / 2)]
  return [(line[0][0] + line[1][0]) / 2, (line[0][1] + line[1][1]) / 2]
}
// Screen-space angle of a line at its midpoint (map rotation is off, so this stays true).
function angle(line) {
  const i = Math.max(1, Math.floor(line.length / 2))
  const [a, b] = [line[i - 1], line[i]]
  const k = Math.cos((a[1] * Math.PI) / 180)
  return (Math.atan2(-(b[1] - a[1]), (b[0] - a[0]) * k) * 180) / Math.PI
}

function placeClass(p) {
  if (p.kind === 'medical_tent') return 'tent'
  if (p.status === 'unusable') return 'x'
  if (p.freshness === 'STALE') return 'stale'
  return ''
}
const STATUS_COLOR = { ok: 'var(--ok)', degraded: 'var(--amb)', unusable: 'var(--red)' }

// Label placements tried in order, as offsets from the anchor point given the label's own size.
const AROUND = (gap) => (w, h) => [
  [w / 2 + gap, 0], [-(w / 2 + gap), 0], [0, -(h / 2 + gap)], [0, h / 2 + gap],
  [w / 2 + gap, -(h / 2 + gap)], [w / 2 + gap, h / 2 + gap], [-(w / 2 + gap), -(h / 2 + gap)], [-(w / 2 + gap), h / 2 + gap],
]
const BELOW = (gap) => (w, h) => [[0, h / 2 + gap], [0, -(h / 2 + gap)], [w / 2 + gap, 0], [-(w / 2 + gap), 0]]
const ABOVE = (w, h) => [[0, -(h / 2 + 4)], [0, h / 2 + 4]]
const AT = (w) => [[0, 0], [0, -16], [0, 16], [-w / 2, 0], [w / 2, 0]]

export function createChart(el, { onSelect, onSite }) {
  const map = new maplibregl.Map({
    container: el,
    style: STYLE,
    center: [28.05, 45.44],
    zoom: 13,
    dragRotate: false,
    pitchWithRotate: false,
    touchPitch: false,
    maxPitch: 0,
    renderWorldCopies: false,
    attributionControl: { compact: false },
  })
  map.touchZoomRotate.disableRotation()
  map.keyboard.disableRotation()
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right')

  const ready = new Promise((resolve) => map.on('load', resolve))
  let drone = null
  ready.then(() => {
    for (const s of ['blocks', 'hazard', 'ellipse', 'routes', 'paths', 'corridors']) map.addSource(s, { type: 'geojson', data: EMPTY })
    for (const l of DATA_LAYERS) map.addLayer(l)
    drone = createDrone(map, maplibregl) // the recon drone and its lines draw themselves every frame
  })

  // ---- context: one background (chart, satellite or terrain) and two overlays (facilities, rain); all opt-in
  const layers = {
    bg: 'chart',
    sat: { ok: null, short: 'checking…' },
    terrain: { ok: null, short: 'checking…' },
    fac: { on: false, ok: null, short: 'checking…' },
    rain: { on: false, ok: null, short: 'needs internet' },
  }
  const below = 'minor' // context sits under the road hairlines and every data layer
  const hide = { layout: { visibility: 'none' } }
  // Satellite: the dated Sentinel-2 scene (s2.json) when it was fetched, else the 2024 EOX mosaic (imagery.json) as the offline backup.
  const meta = (f) => fetch(`/sat/${f}`).then((r) => (r.ok ? r.json() : null)).catch(() => null)
  Promise.all([ready, meta('s2.json').then((m) => m || meta('imagery.json'))]).then(([, m]) => {
    if (!m) return Object.assign(layers.sat, { ok: false, short: 'not downloaded' })
    if (m.kind === 'image') { // SAT-LIVE-1: one dated Sentinel-2 scene from Copernicus (ui/tools/fetch_sentinel2.py)
      const [w, s, e, n] = m.bbox
      map.addSource('sat', { type: 'image', url: `/sat/${m.file}`, coordinates: [[w, n], [e, n], [e, s], [w, s]] })
      map.getSource('sat').attribution = m.attribution
      const day = new Date(`${m.date}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
      Object.assign(layers.sat, { ok: true, short: `Sentinel-2 · ${day} · ${Math.round(m.cloud_cover)} % cloud · not live · can't show damage` })
    } else { // the older EOX yearly mosaic tiles (ui/tools/fetch_imagery.py)
      map.addSource('sat', { type: 'raster', tiles: ['/sat/{z}/{x}/{y}.jpg'], tileSize: 256, minzoom: m.minzoom, maxzoom: m.maxzoom, bounds: m.bbox, attribution: m.attribution })
      Object.assign(layers.sat, { ok: true, short: `Sentinel-2 ${m.year} mosaic (offline backup) · not live · can't show damage` })
    }
    map.addLayer({ id: 'sat', type: 'raster', source: 'sat', ...hide, paint: { 'raster-opacity': 0.92, 'raster-fade-duration': 0 } }, 'water')
  })
  Promise.all([ready, fetch('/terrain/terrain.json').then((r) => (r.ok ? r.json() : null)).catch(() => null), document.fonts.load(`600 12px ${COND}`).catch(() => null), document.fonts.load(`700 13px ${COND}`).catch(() => null)]).then(([, t]) => {
    if (!t) return Object.assign(layers.terrain, { ok: false, short: 'not built' })
    // a diagonal hatch, the chart convention for ground liable to flood
    const hatch = tile(10, null, (g) => {
      g.strokeStyle = 'rgba(18,50,74,.42)'
      g.lineWidth = 1.2
      g.beginPath(); g.moveTo(0, 10); g.lineTo(10, 0); g.moveTo(-5, 5); g.lineTo(5, -5); g.moveTo(5, 15); g.lineTo(15, 5); g.stroke()
    })
    map.addImage('hatch', hatch.img, { pixelRatio: 2 })
    // land cover under everything: a pale tint per kind, and a texture wherever colour alone would carry the meaning
    for (const k of COVER) map.addImage(`lc-${k.id}`, k.tile.img, { pixelRatio: 2 })
    map.addSource('landcover', { type: 'geojson', data: '/basemap/landcover.geojson', attribution: '© OpenStreetMap contributors (ODbL)' })
    map.addLayer({ id: 'landcover', type: 'fill', source: 'landcover', ...hide, filter: ['in', ['get', 'kind'], ['literal', COVER.flatMap((k) => k.kinds)]],
      paint: { 'fill-pattern': ['match', ['get', 'kind'], ...COVER.flatMap((k) => k.kinds.flatMap((kind) => [kind, `lc-${k.id}`])), 'lc-park'] } }, 'water')
    // hill shading from the opened, smoothed GLO-30 grid: ink on slopes facing away from the north-west light, white on the rest
    if (t.relief) {
      const [w, s, e, n] = t.bbox
      map.addSource('relief', { type: 'image', url: `/terrain/${t.relief.file}`, coordinates: [[w, n], [e, n], [e, s], [w, s]] })
      map.addLayer({ id: 'relief', type: 'raster', source: 'relief', ...hide, paint: { 'raster-fade-duration': 0, 'raster-opacity': ['interpolate', ['linear'], ['zoom'], 13, 1, 16, 0.7] } }, 'water')
    }
    map.addSource('lowground', { type: 'geojson', data: '/terrain/lowground.geojson' })
    map.addLayer({ id: 'lowground', type: 'fill', source: 'lowground', ...hide, paint: { 'fill-pattern': 'hatch' } }, below)
    map.addLayer({ id: 'lowground-edge', type: 'line', source: 'lowground', ...hide, paint: { 'line-color': 'rgba(18,50,74,.35)', 'line-width': 0.8 } }, below)
    // contours in sepia, the topographic convention, so they never read as streets; every 50 m is an index contour
    const index = ['==', ['%', ['get', 'elev'], 50], 0]
    map.addSource('contours', { type: 'geojson', data: '/terrain/contours.geojson', attribution: 'Copernicus DEM GLO-30 © DLR e.V. 2010-2014, © Airbus DS 2014-2018' }) // full credit in terrain.json
    map.addLayer({ id: 'contours', type: 'line', source: 'contours', ...hide, layout: { visibility: 'none', 'line-join': 'round' },
      paint: { 'line-color': SEPIA, 'line-opacity': ['case', index, 0.95, 0.6], 'line-width': ['case', index, 2.4, 1] } }, below)
    // height figures along the lines: drawn to images, since the style has no glyph server; index lines at every zoom
    for (let m = t.step_m; m <= t.elev_m[1]; m += t.step_m) map.addImage(`elev-${m}`, figure(String(m), m % 50 === 0).img, { pixelRatio: 2 })
    const lbl = (id, filter, minzoom) => map.addLayer({ id, type: 'symbol', source: 'contours', filter, minzoom,
      layout: { visibility: 'none', 'symbol-placement': 'line', 'symbol-spacing': 420, 'icon-image': ['concat', 'elev-', ['to-string', ['get', 'elev']]],
        'icon-rotation-alignment': 'map', 'icon-keep-upright': true, 'icon-padding': 6 } }, 'blocks')
    lbl('contour-index-labels', index, 0)
    lbl('contour-labels', ['!', index], 14)
    Object.assign(layers.terrain, { ok: true, short: `Hill shading · ${t.step_m} m contours · land cover`, river: t.river_m, low: t.low_m, step: t.step_m,
      hatch: hatch.url, cover: COVER.map((k) => ({ name: k.name, url: k.tile.url, size: k.size })) })
    if (layers.bg === 'terrain') setBackground('terrain') // picked before the terrain files arrived
  })
  Promise.all([ready, fetch('/basemap/facilities.geojson').then((r) => (r.ok ? r.json() : null)).catch(() => null)]).then(([, f]) => {
    if (!f) return Object.assign(layers.fac, { ok: false, short: 'not built' })
    map.addSource('fac', { type: 'geojson', data: f })
    // fuel stations: a hollow ring with a dot (hazard, not a destination); the others are DOM badges in update()
    map.addLayer({ id: 'fuel', type: 'circle', source: 'fac', filter: ['==', ['get', 'kind'], 'fuel'], ...hide,
      paint: { 'circle-radius': 4.5, 'circle-color': '#fff', 'circle-stroke-color': INK, 'circle-stroke-width': 1.5 } })
    layers.fac.data = f.features.filter((x) => x.properties.kind !== 'fuel')
    const n = (k) => f.features.filter((x) => x.properties.kind === k).length
    Object.assign(layers.fac, { ok: true, short: `${n('hospital')} hospitals · ISU · ambulance · ${n('fuel')} fuel` })
  })

  // Rain radar is fetched only when switched on: county-scale tiles (zoom 7 or less), never a point query.
  async function loadRain() {
    try {
      const r = await fetch('https://api.rainviewer.com/public/weather-maps.json', { cache: 'no-store' })
      const j = await r.json()
      const frame = j.radar?.past?.[j.radar.past.length - 1]
      if (!frame) throw new Error('no radar frame')
      if (map.getLayer('rain')) map.removeLayer('rain')
      if (map.getSource('rain')) map.removeSource('rain')
      map.addSource('rain', { type: 'raster', tiles: [`${j.host}${frame.path}/256/{z}/{x}/{y}/2/1_1.png`], tileSize: 256, maxzoom: 7, attribution: 'Rain radar © RainViewer' })
      map.addLayer({ id: 'rain', type: 'raster', source: 'rain', paint: { 'raster-opacity': 0.6 } }, 'blocks')
      const at = new Date(frame.time * 1000).toISOString()
      const age = Math.round((Date.now() - Date.parse(at)) / 60000)
      Object.assign(layers.rain, { ok: true, short: `${hm(at)} local (${dtg(at).slice(2, 7)}) · ${age} min old${age > 180 ? ' · STALE' : ''}` })
    } catch {
      Object.assign(layers.rain, { ok: false, short: 'no data · offline?' })
    }
  }

  const vis = (id, on) => map.getLayer(id) && map.setLayoutProperty(id, 'visibility', on ? 'visible' : 'none')
  async function setBackground(bg) {
    await ready
    layers.bg = bg
    vis('sat', bg === 'sat')
    map.setPaintProperty('water', 'fill-opacity', bg === 'sat' ? 0 : 1) // the imagery shows the river itself
    for (const id of ['landcover', 'relief', 'lowground', 'lowground-edge', 'contours', 'contour-index-labels', 'contour-labels']) vis(id, bg === 'terrain')
  }
  async function setOverlay(name, on) {
    await ready
    layers[name].on = on
    if (name === 'rain') {
      if (on) await loadRain()
      vis('rain', on && layers.rain.ok)
    }
    if (name === 'fac') {
      vis('fuel', on)
      lastView && update(lastView)
    }
  }

  let markers = []
  let fitted = false
  let water = []
  let nameMarker = null
  const more = Object.assign(document.createElement('p'), { className: 'ov more', hidden: true })
  el.append(more) // inside the map, so it never covers the audit strip
  fetch('/basemap/labels.json').then((r) => (r.ok ? r.json() : { water: [] })).then((j) => { water = j.water || []; placeName() }).catch(() => {})

  function add(lngLat, html, opts = {}) {
    const node = document.createElement(opts.tag || 'div')
    node.className = opts.cls || 'tag-map'
    node.innerHTML = html
    if (opts.label) node.setAttribute('aria-label', opts.label)
    if (opts.onClick) node.addEventListener('click', opts.onClick)
    if (opts.rotate != null) node.style.rotate = `${opts.rotate}deg`
    if (opts.pri != null) node.dataset.pri = opts.pri
    // MapLibre positions the outer element with `transform`; scale/rotate live on the inner node so they never move it.
    const wrap = document.createElement('div')
    wrap.className = 'mk'
    wrap.append(node)
    const m = new maplibregl.Marker({ element: wrap, anchor: 'center' }).setLngLat(lngLat).addTo(map)
    m.place = opts.place
    markers.push(m)
    return node
  }

  // Greedy declutter: markers first, then labels by priority; each label takes its first free placement.
  function declutter() {
    // overlays and the river name are obstacles
    const kept = [...el.parentElement.querySelectorAll('.ov:not([hidden])'), nameMarker?.getElement()].filter(Boolean).map((o) => o.getBoundingClientRect())
    const box = el.getBoundingClientRect()
    const out = (r) => r.left < box.left || r.right > box.right || r.top < box.top || r.bottom > box.bottom // labels stay inside the map
    const hit = (r) => out(r) || kept.some((k) => r.left < k.right && r.right > k.left && r.top < k.bottom && r.bottom > k.top)
    const pad = (r) => ({ left: r.left - 3, right: r.right + 3, top: r.top - 2, bottom: r.bottom + 2 })
    let hidden = 0
    const ordered = markers.filter((m) => m.getElement().firstChild.dataset.pri != null)
      .sort((a, b) => a.getElement().firstChild.dataset.pri - b.getElement().firstChild.dataset.pri)
    for (const m of ordered) {
      const n = m.getElement().firstChild
      n.style.visibility = ''
      if (!m.place) {
        kept.push(pad(n.getBoundingClientRect()))
        continue
      }
      const { width: w, height: h } = n.getBoundingClientRect()
      const spot = m.place(w, h).find((off) => {
        m.setOffset(off)
        return !hit(pad(n.getBoundingClientRect()))
      })
      if (spot) kept.push(pad(n.getBoundingClientRect()))
      else {
        n.style.visibility = 'hidden' // no free spot at this zoom
        hidden++
      }
    }
    more.hidden = !hidden
    more.textContent = `${hidden} ${hidden === 1 ? 'label' : 'labels'} hidden · zoom in`
  }
  map.on('moveend', declutter)
  el.parentElement.addEventListener('toggle', declutter, true) // the key opening or closing moves an obstacle

  // Name the river at the fairway vertex nearest the middle of the view.
  function placeName() {
    if (!water.length) return
    const c = map.getCenter()
    const b = map.getBounds()
    for (const w of water) {
      const pts = (w.line || []).filter((p) => b.contains(p))
      if (!pts.length) continue
      const p = pts.reduce((a, q) => (Math.hypot(q[0] - c.lng, q[1] - c.lat) < Math.hypot(a[0] - c.lng, a[1] - c.lat) ? q : a))
      if (!nameMarker) {
        const n = document.createElement('div')
        n.className = 'water-name'
        n.textContent = w.name
        nameMarker = new maplibregl.Marker({ element: n, anchor: 'center' }).setLngLat(p).addTo(map)
      } else nameMarker.setLngLat(p)
    }
  }
  map.on('moveend', placeName)

  let lastView = null
  async function update(view) {
    await ready
    lastView = view
    const { places, routes, blocks, hazard, ellipse, assigned, sel, related, assignment } = view
    const flows = (assignment?.flows || []).filter((f) => f.place && f.path?.length >= 2)
    map.getSource('blocks').setData(blocks || EMPTY)
    map.getSource('hazard').setData(hazard || EMPTY)
    map.getSource('routes').setData(routes || EMPTY)
    map.getSource('corridors').setData(fc((view.corridors?.features || []).filter((x) => x.geometry)))
    map.getSource('ellipse').setData(ellipse?.ring ? fc([{ type: 'Feature', geometry: { type: 'Polygon', coordinates: [ellipse.ring] }, properties: {} }]) : EMPTY)
    for (const [id, prop, rest, back] of STEP_BACK) map.setPaintProperty(id, prop, sel ? back : rest)
    map.getSource('paths').setData(fc(flows.map((f) => ({ type: 'Feature', geometry: { type: 'LineString', coordinates: f.path }, properties: { block: f.block, place: f.place } }))))
    map.setFilter('paths-sel', ['==', ['get', 'place'], sel || ''])
    map.setFilter('routes-sel', ['in', ['get', 'id'], ['literal', sel ? flows.filter((f) => f.place === sel).flatMap((f) => f.route_ids || []) : []]])

    for (const m of markers) m.remove()
    markers = []
    el.classList.toggle('has-sel', !!sel)

    for (const f of places?.features || []) {
      const p = f.properties
      const node = add(f.geometry.coordinates, `<span>${esc(p.id)}</span>`, {
        tag: 'button',
        pri: 0,
        cls: `pm ${placeClass(p)}${sel === p.id ? ' sel' : ''}`,
        label: `${p.id}, ${p.kind === 'medical_tent' ? 'medical tent' : p.status}, ${p.freshness}, margin ${margin(p.margin_h_low, p.margin_h_high)}`,
        onClick: () => onSelect(p.id),
      })
      node.style.setProperty('--c', STATUS_COLOR[p.status] || INK)
      node.type = 'button'
      node.dataset.k = `pm:${p.id}`
      const own = sel === p.id ? ' rel' : ''
      if (p.kind === 'medical_tent') {
        add(f.geometry.coordinates, `${esc(p.id)} · medical tent`, { pri: 3, place: AROUND(22), cls: `tag-map${own}` })
      } else if (p.status !== 'ok' || p.freshness === 'STALE' || p.occupancy >= p.capacity) {
        // status is never colour alone: every non-ok marker carries its word
        const note = p.status === 'unusable' ? `UNUSABLE · ${margin(0, 0)}`
          : [p.occupancy >= p.capacity ? 'FULL' : p.status.toUpperCase(), p.freshness === 'STALE' && 'STALE'].filter(Boolean).join(' · ')
        add(f.geometry.coordinates, esc(note), { pri: own ? -1 : 1, place: BELOW(own ? 32 : 22), cls: `tag-map${p.status === 'unusable' ? ' red' : ''}${own}` })
      }
    }

    for (const f of routes?.features || []) {
      const r = f.properties
      const line = coords(f.geometry)
      const mid = midpoint(line)
      if (r.verdict === 'BLOCKED') add(mid, '', { cls: 'strike', rotate: angle(line) + 90, pri: 0 })
      add(mid, `${esc(r.id)} ${esc(r.verdict)} ${r.conf != null ? r.conf.toFixed(2) : ''}<small>${esc(r.evidence || r.source || '')}${r.triage_note ? ' · VLM note' : ''}</small>`, {
        pri: r.verdict === 'BLOCKED' ? 1 : 2, place: AROUND(22), cls: `tag-map${r.verdict === 'BLOCKED' ? ' red' : ''}`,
      })
    }

    for (const f of flows.filter((x) => x.place === sel)) {
      const who = f.block.startsWith('evac:') ? `${f.block.slice(5)} evacuees` : f.block
      add(midpoint(f.path), `${esc(who)} · ${f.walk_min != null ? `${Math.round(f.walk_min)} min` : ''}`, { pri: 1, place: AROUND(10), cls: 'tag-map rel walk' })
    }

    // officer-added places: a dashed ring (estimated line form) until the engine knows them
    for (const p of view.registry || []) {
      const node = add([p.lon, p.lat], `<span>${esc(p.id.replace(/^([PT])-0*/, '$1'))}</span>`, {
        tag: 'button', pri: 0, cls: `pm reg${p.kind === 'medical_tent' ? ' tent' : ''}${sel === p.id ? ' sel' : ''}`,
        label: `${p.id} ${p.name}, officer entry, unverified`, onClick: () => onSelect(p.id),
      })
      node.type = 'button'
      node.dataset.k = `pm:${p.id}`
      add([p.lon, p.lat], `${esc(p.name)}<small>OFFICER ENTRY · UNVERIFIED</small>`, { pri: 3, place: BELOW(22), cls: `tag-map${sel === p.id ? ' rel' : ''}` })
    }
    // candidate sites (SITE-1/SITE-2): a diamond; dashed while ranked, solid once verified, struck when rejected, faint when excluded
    for (const f of view.sites?.features || []) {
      const p = f.properties
      const st = String(p.suitability).toLowerCase()
      const node = add(f.geometry.coordinates, `<span>${esc(p.id.replace(/^C-0*/, 'C'))}</span>`, {
        tag: 'button', pri: st === 'excluded' ? 4 : 1, cls: `pm site s-${st}`,
        label: `${p.id}, candidate ${p.kind === 'medpoint' ? 'medical post' : 'shelter'}, ${p.suitability}${p.rank ? `, rank ${p.rank}` : ''}${p.drone_rank ? `, drone queue ${p.drone_rank}` : ''}`,
        onClick: () => onSite?.(p.id),
      })
      node.type = 'button'
      node.dataset.k = `site:${p.id}`
      if (st !== 'excluded') {
        const note = [p.suitability + (p.rank ? ` #${p.rank}` : ''), p.drone_rank && `DRONE ${p.drone_rank}`].filter(Boolean).join(' · ')
        add(f.geometry.coordinates, esc(note), { pri: 3, place: BELOW(20), cls: `tag-map${st === 'rejected' ? ' red' : ''}` })
      }
    }
    for (const f of (view.corridors?.features || []).filter((x) => x.geometry)) {
      const c = f.properties
      add(midpoint(coords(f.geometry)), `${esc(c.id)} · ${c.minutes != null ? `${Math.round(c.minutes)} min` : ''}<small>CORRIDOR · COURIERS</small>`, { pri: 3, place: AROUND(14), cls: 'tag-map' })
    }
    if (view.addingPin) add([view.addingPin.lon, view.addingPin.lat], '<span>NEW</span>', { pri: 0, cls: 'pm reg new' })

    if (layers.fac.on) {
      for (const f of layers.fac.data || []) {
        const p = f.properties
        const badge = { hospital: 'H', fire: 'ISU', ambulance: 'A' }[p.kind]
        add(f.geometry.coordinates, badge, { pri: 0, cls: `fac fac-${p.kind}`, label: `${p.kind}: ${p.name}` })
        add(f.geometry.coordinates, esc(p.name.split('"')[0].trim()), { pri: 5, place: AROUND(14), cls: 'tag-map fac-name' })
      }
    }

    for (const f of hazard?.features || []) {
      add(north(coords(f.geometry)), `CORDON · ${esc(f.properties.label)}`, { pri: 3, place: ABOVE, cls: 'tag-map n' })
    }
    if (ellipse?.ring) add(north(ellipse.ring), `GALILEO ALERT · ${esc(ellipse.ellipse_km2)} km²`, { pri: 3, place: ABOVE, cls: 'tag-map n' })

    for (const f of blocks?.features || []) {
      const b = f.properties
      const un = !assigned.has(b.id)
      add(centre(coords(f.geometry)), `<span class="blk ${un ? 'un-a' : ''}"><i></i>${esc(b.id)} · ${esc(b.pop)} people${un ? ' · unassigned' : ''}</span>`, {
        pri: un ? 2 : 4, place: AT, cls: `tag-map${related.has(b.id) ? ' rel' : ''}`, // unassigned people outrank other block ids
      })
    }

    if (!fitted && places?.features?.length) {
      const pts = [places, blocks, hazard, routes].flatMap((x) => (x?.features || []).flatMap((f) => coords(f.geometry)))
      if (ellipse?.ring) pts.push(...ellipse.ring)
      const b = pts.reduce((bb, c) => bb.extend(c), new maplibregl.LngLatBounds(pts[0], pts[0]))
      const wide = el.clientWidth > 700 // the key overlays the top right on wide screens
      map.fitBounds(b, { padding: wide ? { top: 70, bottom: 40, left: 40, right: 270 } : 36, maxZoom: 15, duration: 0 })
      fitted = true
      placeName()
    }
    declutter()
  }

  function focus(id, places) {
    const f = places?.features?.find((x) => x.properties.id === id)
    if (f && !map.getBounds().contains(f.geometry.coordinates)) map.easeTo({ center: f.geometry.coordinates, duration: 250 })
  }

  // pick mode: the next map click places a pin (adding a shelter or a medical post)
  let pick = null
  map.on('click', (e) => pick && pick(e.lngLat))
  function setPick(fn) {
    pick = fn
    map.getCanvas().style.cursor = fn ? 'crosshair' : ''
  }

  const setDrone = (d) => ready.then(() => drone?.set(d))
  return { update, focus, map, layers, setBackground, setOverlay, setPick, setDrone }
}
