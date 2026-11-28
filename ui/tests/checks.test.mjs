// node --test ui/tests/checks.test.mjs : location rules against the real basemap and the IFACE-3 sample
import { test } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { buildContext, checkPlace, inPolygon, metres, sensorAlarm, applyOverrides } from '../src/checks.js'

const root = new URL('../../', import.meta.url)
const basemap = JSON.parse(fs.readFileSync(new URL('ui/public/basemap/galati.geojson', root)))
const hazard = JSON.parse(fs.readFileSync(new URL('data/out/sample/hazard.geojson', root)))
const places = JSON.parse(fs.readFileSync(new URL('data/out/sample/places.geojson', root))).features.map((f) => ({ id: f.properties.id, kind: f.properties.kind, lon: f.geometry.coordinates[0], lat: f.geometry.coordinates[1] }))
const world = { ctx: buildContext(basemap, null), cordon: hazard.features[0].geometry, places }
const rules = (p) => checkPlace(p, world).map((x) => `${x.rule}:${x.sev}`)

test('geometry basics', () => {
  assert.ok(inPolygon([0.5, 0.5], { type: 'Polygon', coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]] }))
  assert.ok(Math.abs(metres([28, 45.4], [28, 45.41]) - 1105.7) < 1)
})
test('a pin in the Danube is blocked', () => {
  assert.ok(rules({ id: 'X', kind: 'shelter', lon: 28.0616, lat: 45.42829 }).includes('L2:BLOCK')) // on the Danube fairway
})
test('swapped coordinates are caught with a hint', () => {
  const f = checkPlace({ id: 'X', kind: 'shelter', lon: 45.435, lat: 28.04 }, world)
  assert.equal(f[0].rule, 'L1')
  assert.match(f[0].text, /swapped/)
})
test('the sample shelter inside the cordon is blocked; a medical post there needs a CCP', () => {
  const s3 = places.find((p) => p.id === 'S3')
  assert.ok(rules(s3).includes('L3:BLOCK'))
  const m = checkPlace({ ...s3, id: 'T', kind: 'medical_tent' }, world).find((x) => x.rule === 'L3')
  assert.equal(m.overridable, 'ccp')
})
test('near the cordon: a note for shelters, a warning for medical posts', () => {
  const p = { id: 'Y', lon: 28.0405, lat: 45.441 }
  assert.ok(rules({ ...p, kind: 'shelter' }).includes('L4:NOTE'))
  assert.ok(rules({ ...p, kind: 'medical_tent' }).includes('L4:WARN'))
})
test('a second pin on top of S1 is a possible duplicate', () => {
  const s1 = places.find((p) => p.id === 'S1')
  assert.ok(rules({ id: 'NEW', kind: 'shelter', lon: s1.lon + 0.0001, lat: s1.lat }).includes('L6:NOTE'))
})
test('an override keeps the finding and records the reason until it expires', () => {
  const f = [{ rule: 'L3', sev: 'BLOCK' }]
  const o = [{ place: 'S3', rule: 'L3', reason: 'basement under the cordon is intact', expires: '2999-01-01T00:00:00Z' }]
  assert.equal(applyOverrides(f, o, 'S3')[0].override.reason, 'basement under the cordon is intact')
  assert.equal(applyOverrides(f, [{ ...o[0], expires: '2000-01-01T00:00:00Z' }], 'S3')[0].override, undefined)
})
test('no OK while a sensor is over its alarm line', () => {
  assert.match(sensorAlarm({ co_ppm: 61 }), /CO 61/)
  assert.equal(sensorAlarm({ co_ppm: 38 }), null)
  assert.match(sensorAlarm({ gas_alarm: true }), /detector/)
})
