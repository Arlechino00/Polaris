// DRONE-VIEW-1: while our recon drone orbits a candidate site, a pinned panel shows a SIMULATED camera view (a small
// tilted second map that follows the drone, with a HUD) and the land assessment of the site under it. It is map
// imagery, not a camera feed, and says so on every frame. Civil scope: our own drone checking a site, never a threat.
import { esc } from './fmt.js'
import { SOURCES, STATES, landRows } from './land.js'

const SRC = { EMS: ['Copernicus EMS', 'REPLAY'], S1: ['Sentinel-1', 'REAL DATA'], DEM: ['GLO-30 DEM', 'REAL DATA'], DRONE: ['Drone frame', 'SIMULATED'], NODE: ['Dropped sensor', 'SIMULATED'] }
// The rows come from LAND-VIS-1's shared landRows(), so the drone view and the Sites tab never disagree; while the
// drone is over the site, an on-site look not yet decided reads PENDING.
function droneRows(p, phase) {
  const flying = phase === 'recon' || phase === 'drop'
  return landRows(p).rows.map((r) => (r.key === 'look' && flying && r.state === 'none'
    ? { ...r, state: 'pending', detail: phase === 'drop' ? 'Dropping a sensor now' : 'Recon pass in progress' } : r))
}

const CROSS = '<svg viewBox="0 0 120 120" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2"><circle cx="60" cy="60" r="22"/><path d="M60 20v22M60 78v22M20 60h22M78 60h22"/></g><circle cx="60" cy="60" r="2.5" fill="currentColor"/></svg>'

export function createDroneCam(map, maplibregl) {
  const host = map.getContainer()
  const el = document.createElement('section')
  el.className = 'dcam'
  el.hidden = true
  el.setAttribute('aria-label', 'Simulated drone view')
  el.innerHTML = `<header><b class="dcam-t"></b><span class="tg">SIMULATED</span></header>
    <div class="dcam-view"><div class="dcam-map"></div>
      <div class="dcam-hud"><span class="rec">● REC</span><span class="hdg"></span><span class="cross">${CROSS}</span>
        <span class="bl"></span><span class="note">Map imagery, not a camera feed</span></div></div>
    <div class="dcam-land"></div>`
  host.appendChild(el)
  const title = el.querySelector('.dcam-t')
  const hdg = el.querySelector('.hdg')
  const bl = el.querySelector('.bl')
  const land = el.querySelector('.dcam-land')
  let cam = null
  let landKey = ''
  let ring = ''

  function ensureCam(at) {
    if (cam) return
    const style = {
      version: 8,
      sources: { base: { type: 'geojson', data: '/basemap/galati.geojson' }, site: { type: 'geojson', data: { type: 'FeatureCollection', features: [] } } },
      layers: [
        { id: 'bg', type: 'background', paint: { 'background-color': '#B9B4A6' } },
        { id: 'water', type: 'fill', source: 'base', filter: ['==', ['get', 'kind'], 'water'], paint: { 'fill-color': '#8DB4C6' } },
        { id: 'roads', type: 'line', source: 'base', filter: ['in', ['get', 'kind'], ['literal', ['major', 'minor']]], paint: { 'line-color': 'rgba(255,255,255,.8)', 'line-width': ['match', ['get', 'kind'], 'major', 5, 3] } },
        // the site under check: a ring the size of the recon orbit, so the "camera" shows what it is looking at
        { id: 'site-ring', type: 'circle', source: 'site', paint: { 'circle-radius': 46, 'circle-color': 'rgba(176,37,125,.12)', 'circle-stroke-color': '#E04BA8', 'circle-stroke-width': 3, 'circle-pitch-alignment': 'map' } },
        { id: 'site-dot', type: 'circle', source: 'site', paint: { 'circle-radius': 6, 'circle-color': '#E04BA8', 'circle-stroke-color': '#fff', 'circle-stroke-width': 2, 'circle-pitch-alignment': 'map' } },
      ],
    }
    cam = new maplibregl.Map({ container: el.querySelector('.dcam-map'), style, center: [at.lon, at.lat], zoom: 16.4, pitch: 50, bearing: 0, interactive: false, attributionControl: false, fadeDuration: 0 })
    fetch('/sat/imagery.json').then((r) => (r.ok ? r.json() : null)).then((m) => {
      if (!m || !cam) return
      const add = () => {
        cam.addSource('sat', { type: 'raster', tiles: ['/sat/{z}/{x}/{y}.jpg'], tileSize: 256, minzoom: m.minzoom, maxzoom: m.maxzoom, bounds: m.bbox })
        cam.addLayer({ id: 'sat', type: 'raster', source: 'sat', paint: { 'raster-opacity': 0.9, 'raster-fade-duration': 0, 'raster-resampling': 'linear' } }, 'water')
      }
      if (cam.isStyleLoaded()) add()
      else cam.once('load', add)
    }).catch(() => {})
  }

  // st: the drone state from drone.js; site: the candidate's sites.geojson properties, when known
  function show(st, site, name) {
    if (!st || !(st.phase === 'recon' || st.phase === 'drop')) return hide()
    ensureCam(st.pos)
    if (el.hidden) { el.hidden = false; cam.resize() }
    cam.jumpTo({ center: [st.pos.lon, st.pos.lat], bearing: st.heading ?? 0 })
    title.textContent = `Drone view · D1 over ${name || st.task || 'site'}`
    hdg.textContent = st.heading != null ? `HDG ${String(Math.round(st.heading) % 360).padStart(3, '0')}°` : ''
    bl.textContent = `${st.alt != null ? `ALT ${Math.round(st.alt)} m` : ''} · ${st.phase === 'drop' ? 'DROPPING SENSOR' : 'RECON ORBIT'} · OSNMA SIMULATED`
    const at = st.target || (site && site.lon != null ? site : null)
    const ringKey = at ? `${at.lon},${at.lat}` : ''
    if (ringKey !== ring && cam.getSource('site')) { // the camera's style loads after the first frame, so retry until it takes
      ring = ringKey
      cam.getSource('site').setData(at ? { type: 'Feature', geometry: { type: 'Point', coordinates: [at.lon, at.lat] }, properties: {} } : { type: 'FeatureCollection', features: [] })
    }
    const key = `${st.task}|${st.phase}|${site?.suitability}|${(site?.reasons || []).join(',')}`
    if (key === landKey) return
    landKey = key
    if (!site) { land.innerHTML = `<p class="quiet">No land assessment for ${esc(st.task || 'this site')} in sites.geojson.</p>`; return }
    const rows = droneRows(site, st.phase)
    const ev = (site.evidence || []).map((k) => SRC[k] ? `<span class="src">${esc(SRC[k][0])} <span class="tg">${esc(SRC[k][1])}</span></span>` : '').join('')
    land.innerHTML = `<p class="dcam-site"><b>${esc(site.name || site.id)}</b> <span class="suit s-${esc(String(site.suitability || '').toLowerCase())}">${esc(site.suitability || '–')}${site.rank ? ` #${site.rank}` : ''}</span></p>
      <ul>${rows.map((r) => `<li class="lr-${esc(r.state)}"><span class="lv">${STATES[r.state] || esc(r.state)}</span><span><b>${esc(r.name)}</b> ${esc(r.detail)}${(r.src || []).length ? ` <small>${r.src.map((k) => esc(SOURCES[k]?.t || k)).join(' · ')}</small>` : ''}</span></li>`).join('')}</ul>
      ${ev ? `<p class="dcam-ev">${ev}</p>` : ''}`
  }

  function hide() {
    if (!el.hidden) el.hidden = true
  }
  return { show, hide }
}
