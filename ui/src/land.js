// Land assessment of a candidate site (LAND-VIS-1): which risks were checked, by which source, and what they found.
// Read-only over the SITE-1 screen and SITE-2 drone check (`suitability`, `reasons`, `evidence` in sites.geojson):
// nothing here scores a site, it only sorts the screen's own findings by risk and source.
// Civil scope: the conflict row says whether a site is inside the authority's closed area, never where a threat is.

export const SOURCES = {
  sat: { t: 'SATELLITE', d: 'Copernicus EMS · Sentinel-1 · GLO-30 DEM' },
  drone: { t: 'DRONE', d: 'Recon frame · Galileo OSNMA fix · dropped sensor' },
  sensor: { t: 'SENSORS', d: 'Shelter and drone-dropped nodes' },
  cordon: { t: 'CORDON', d: 'Authority hazard zone' },
}
export const STATES = { clear: 'CLEAR', risk: 'RISK', pending: 'PENDING', none: 'NOT CHECKED' }

const SCREENED = 'hazard-excluded / terrain-screened' // the screen's "passed" marker, not a finding
const pct = (x) => `${Math.round(Number(x) * 100)} %`

// One row per risk: { key, name, state, detail, src: [source keys] }
export function landRows(p) {
  const R = p.reasons || []
  const E = new Set(p.evidence || [])
  const st = p.suitability
  const used = new Set([SCREENED])
  const take = (re) => R.filter((r) => re.test(r) && used.add(r))
  const excluded = st === 'EXCLUDED'
  const rows = []

  // Conflict / hazard zone: the authority cordon, plus GNSS interference a node reported near the site.
  const cordon = take(/^inside hazard polygon$/)
  const gnss = take(/^GNSS interference at /)
  rows.push({
    key: 'conflict', name: 'Conflict / hazard zone',
    state: cordon.length || gnss.length ? 'risk' : 'clear',
    detail: [cordon.length && 'Inside the authority cordon', ...gnss].filter(Boolean).join(' · ') || 'Outside the authority cordon',
    src: ['cordon', ...(gnss.length ? ['sensor'] : [])],
  })

  // Flooding: the Copernicus EMS footprint and Sentinel-1 standing water.
  const ems = take(/^inside EMS footprint$/)
  const s1 = take(/^S1 water /)
  const flood = [ems.length && 'Inside the Copernicus EMS flood footprint', ...s1.map((r) => `Sentinel-1 water ${r.split(' ').pop()}`)].filter(Boolean)
  rows.push({
    key: 'flood', name: 'Flooding',
    state: flood.length ? 'risk' : E.has('EMS') || E.has('S1') ? 'clear' : 'none',
    detail: flood.join(' · ') || (E.has('EMS') || E.has('S1') ? 'Outside the flood footprint, no standing water' : 'No satellite flood product here'),
    src: ['sat'],
  })

  // Terrain: GLO-30 slope and low ground.
  const low = take(/^low DEM terrain$/)
  const slope = take(/^slope /)
  const gap = take(/^DEM terrain data incomplete$/)
  const terr = [low.length && 'Low ground', ...slope.map((r) => { const [, a, b] = r.match(/slope ([\d.]+) exceeds ([\d.]+)/) || []; return a ? `Slope ${pct(a)} (limit ${pct(b)})` : r })].filter(Boolean)
  rows.push({
    key: 'terrain', name: 'Terrain',
    state: terr.length ? 'risk' : gap.length ? 'pending' : E.has('DEM') ? 'clear' : 'none',
    detail: terr.join(' · ') || (gap.length ? 'Terrain data incomplete' : E.has('DEM') ? 'Gentle slope, above low ground' : 'No terrain data here'),
    src: ['sat'],
  })

  // Air and fire: gas, CO and smoke from shelter nodes and the sensor the drone drops.
  const air = take(/^(gas alarm|CO [\d.]+ ppm|smoke) at /)
  const settling = take(/awaiting drone sensor/)
  const silent = take(/^drone sensor silent$/)
  const unsensed = take(/^not sensed$/)
  const stale = take(/^no recent sensor readings$/)
  let airState = 'clear'
  let airDetail = 'Sensor readings normal'
  if (air.length) [airState, airDetail] = ['risk', air.join(' · ')]
  else if (st === 'VERIFIED') airDetail = 'Drone-dropped sensor settled, readings normal'
  else if (excluded) [airState, airDetail] = ['none', 'Not sensed · ruled out by the screen']
  else if (settling.length) { const left = (settling[0].match(/\((\d+ min left)\)/) || [])[1]; [airState, airDetail] = ['pending', left ? `Drone-dropped sensor settling (${left})` : 'Waiting for the drone-dropped sensor'] }
  else if (silent.length) [airState, airDetail] = ['pending', 'Drone-dropped sensor went silent']
  else if (stale.length) [airState, airDetail] = ['pending', 'No recent ground sensor reading']
  else if (unsensed.length || !E.has('NODE')) [airState, airDetail] = st === 'RANKED' ? ['pending', 'No ground sensor yet · the drone drops one'] : ['none', 'No ground sensor near the site']
  rows.push({ key: 'air', name: 'Air and fire', state: airState, detail: airDetail, src: ['sensor'] })

  // On-site look: the drone's recon frame over the site, on a Galileo OSNMA-authenticated fix.
  const rejected = take(/^(drone inspection rejected site|drone frame blocked)$/)
  const unauth = take(/^drone fix not authenticated$/)
  const clearFrame = take(/^(drone frame clear|drone recon clear)/)
  take(/^awaiting drone sortie$/)
  let look
  if (rejected.length) look = ['risk', 'Drone frame shows the site damaged or blocked']
  else if (unauth.length) look = ['pending', 'Flown, but the fix is not OSNMA-authenticated · fly again']
  else if (st === 'VERIFIED' || clearFrame.length || settling.length) look = ['clear', 'Recon frame clear · OSNMA-authenticated fix']
  else if (excluded) look = ['none', 'Not flown · ruled out by the screen']
  else if (st === 'REJECTED') look = ['none', E.has('DRONE') ? 'No frame verdict · rejected on another finding' : 'Not flown · rejected on another finding']
  else look = ['pending', `Awaiting drone flight${p.drone_rank ? ` · #${p.drone_rank} in queue` : ''}`]
  rows.push({ key: 'look', name: 'On-site look', state: look[0], detail: look[1], src: ['drone'] })

  return { rows, other: R.filter((r) => !used.has(r)) }
}

// Which sources looked at this site, from the screen's evidence codes.
export function sourcesUsed(p) {
  const E = new Set(p.evidence || [])
  return {
    sat: ['EMS', 'S1', 'DEM'].some((c) => E.has(c)),
    drone: E.has('DRONE'),
    sensor: E.has('NODE'),
  }
}
