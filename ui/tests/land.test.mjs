// node --test ui/tests/land.test.mjs : the land assessment sorts the SITE-1/SITE-2 findings by risk and source
import { test } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { landRows, sourcesUsed } from '../src/land.js'

const root = new URL('../../', import.meta.url)
const load = (n) => Object.fromEntries(JSON.parse(fs.readFileSync(new URL(`data/out/sample/${n}.geojson`, root))).features.map((f) => [f.properties.id, f.properties]))
const verified = load('sites_verified') // after the drone sortie
const before = load('sites') // before it
const grid = (p) => Object.fromEntries(landRows(p).rows.map((r) => [r.key, r.state]))
const row = (p, k) => landRows(p).rows.find((r) => r.key === k)

test('every site gets the same five risks, each with a source', () => {
  for (const p of [...Object.values(verified), ...Object.values(before)]) {
    const { rows } = landRows(p)
    assert.deepEqual(rows.map((r) => r.key), ['conflict', 'flood', 'terrain', 'air', 'look'], p.id)
    for (const r of rows) assert.ok(r.src.length && r.detail, `${p.id} ${r.key}`)
  }
})
test('no screen finding is dropped: every reason lands in a row', () => {
  for (const p of [...Object.values(verified), ...Object.values(before)]) assert.deepEqual(landRows(p).other, [], p.id)
})
test('C-004 verified: clear on every risk, checked by satellite, drone and sensors', () => {
  assert.deepEqual(grid(verified['C-004']), { conflict: 'clear', flood: 'clear', terrain: 'clear', air: 'clear', look: 'clear' })
  assert.deepEqual(sourcesUsed(verified['C-004']), { sat: true, drone: true, sensor: true })
})
test('C-003: inside the cordon, flooded on EMS and Sentinel-1, low ground', () => {
  const p = verified['C-003']
  assert.deepEqual(grid(p), { conflict: 'risk', flood: 'risk', terrain: 'risk', air: 'none', look: 'none' })
  assert.match(row(p, 'flood').detail, /EMS.*Sentinel-1 water 0\.8/)
})
test('C-001: gas alarm and CO at S1 are an air risk, never flown', () => {
  const p = verified['C-001']
  assert.equal(row(p, 'air').state, 'risk')
  assert.match(row(p, 'air').detail, /gas alarm at S1 · CO 61 ppm at S1/)
  assert.equal(row(p, 'look').state, 'none')
})
test('C-007: slope over the limit, in per cent', () => {
  assert.equal(row(verified['C-007'], 'terrain').state, 'risk')
  assert.equal(row(before['C-007'], 'terrain').detail, 'Slope 19 % (limit 15 %)')
})
test('drone states: rejected frame, unauthenticated fix, settling sensor, queued flight', () => {
  assert.equal(row(verified['C-006'], 'look').state, 'risk')
  assert.equal(row(before['C-004'], 'look').state, 'pending')
  assert.match(row(before['C-004'], 'look').detail, /OSNMA/)
  assert.equal(row(verified['C-008'], 'air').detail, 'Drone-dropped sensor settling (6 min left)')
  assert.equal(row(verified['C-008'], 'look').state, 'clear')
  assert.equal(row(before['C-008'], 'look').detail, 'Awaiting drone flight · #2 in queue')
})
test('GNSS interference near a site is a conflict-zone risk from the sensors', () => {
  const r = row({ suitability: 'RANKED', reasons: ['GNSS interference at S3', 'hazard-excluded / terrain-screened'], evidence: ['DEM', 'NODE'] }, 'conflict')
  assert.equal(r.state, 'risk')
  assert.deepEqual(r.src, ['cordon', 'sensor'])
})
