// Right rail, in three tabs: Decide (what waits for the officer), Shelters (list, then one shelter's
// analysis with its sensor charts) and Nodes (what needs a technician, then every node's health).
import { droneSvg } from './drone.js'
import { levelOf } from './chartfull.js'
import { dtg, esc, hm, hmz, hours, margin, reasonText, readingText, truthOf, when } from './fmt.js'
import { SOURCES, STATES, landRows, sourcesUsed } from './land.js'

const STATUS = {
  ok: { c: 'var(--ok)', t: 'OK' },
  degraded: { c: 'var(--amb)', t: 'DEGRADED' },
  unusable: { c: 'var(--red)', t: 'UNUSABLE' },
}
const GAUGE_MAX_H = 12
export const minutesBetween = (a, b) => Math.max(0, Math.round((new Date(b) - new Date(a)) / 60000))
const who = (block) => (block.startsWith('evac:') ? `${block.slice(5)} evacuees` : block)
const byTime = (a, b) => String(a.rx_ts).localeCompare(String(b.rx_ts))
const CHEV_DOWN = '<svg class="chev" width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
const CHEV_LEFT = '<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'

function lastEnv(events, node) {
  for (let i = events.length - 1; i >= 0; i--) if (events[i].node === node && events[i].type === 'shelter_env') return events[i]
  return null
}
// The node's own reasons win over a reading of raw fields (a "gas high" the node judged a sensor fault is not proof).
const proofOf = (ev) => (ev?.assess?.reasons?.length ? ev.assess.reasons.join(' · ') : readingText(ev))

// ---------------------------------------------------------------- Decide tab
// What a route is like on the ground (engine/route_profile.py), so whoever sends people or couriers knows first.
// Danger and check flags are listed; notes fold away. The level is a word, never colour alone.
const COND_LVL = { danger: 'DANGER', warn: 'CHECK', info: 'NOTE' }
// The street weather the route flags used (WEATHER-1): a labelled replay or feed, never a shelter's inside air.
function weatherLine(w) {
  if (!w || !Number.isFinite(w.t_c)) return ''
  const [label, data] = String(w.source || 'SCENARIO').split(/ \((.*)\)$/)
  const rain = typeof w.rain === 'boolean' ? (w.rain ? ' · rain' : ' · no rain') : Number.isFinite(w.rain) ? (w.rain > 0 ? ` · rain ${w.rain} mm` : ' · no rain') : ''
  return `<p class="wx">Street weather ${Math.round(w.t_c * 10) / 10} °C${Number.isFinite(w.rh) ? ` · ${Math.round(w.rh)} % RH` : ''}${rain}${w.ts ? ` · ${esc(dtg(w.ts))}` : ''} <span class="tg" title="${esc(w.source || '')}">${esc(label)}</span>${data ? ` <small>${esc(data.split(',')[0])}</small>` : ''}</p>`
}

function condList(c) {
  if (!c) return ''
  const km = c.length_m >= 1000 ? `${(c.length_m / 1000).toFixed(1)} km` : `${Math.round(c.length_m)} m`
  const climbFlag = (c.flags || []).some((f) => f.code === 'climb') // its text carries the climb; one number, not two
  const head = `<p class="cond-sum">${km}${c.climb_m != null && !climbFlag ? ` · up ${Math.round(c.climb_m)} m · down ${Math.round(c.descent_m)} m` : ''}</p>`
  const row = (f) => {
    const [label, data] = String(f.source || '').split(/ \((.*)\)$/)
    return `<li class="cl-${esc(f.level)}"><span class="lv">${COND_LVL[f.level] || 'NOTE'}</span><span>${esc(f.text)} <span class="tg" title="${esc(f.source || '')}">${esc(label)}</span>${data ? ` <small>${esc(data.split(',')[0])}</small>` : ''}</span></li>`
  }
  const top = (c.flags || []).filter((f) => f.level !== 'info')
  const notes = (c.flags || []).filter((f) => f.level === 'info')
  return `<div class="cond">${head}${top.length ? `<ul>${top.map(row).join('')}</ul>` : ''}${notes.length ? `<details><summary>${notes.length} note${notes.length > 1 ? 's' : ''} on this route</summary><ul>${notes.map(row).join('')}</ul></details>` : ''}</div>`
}

// A second, independent model's read of the same event (MODELS-VIS-1): agreement is evidence, disagreement a reason
// to look twice. A non-independent check (agree: null) says so instead of counting as agreement.
function secondLine(r) {
  const o = r?.second
  if (!o) return ''
  const name = /svm/i.test(`${o.model || ''} ${o.source || ''}`) ? 'SVM' : (o.source || 'second model')
  const verdict = r.agree === true ? 'agrees' : r.agree === false ? `disagrees · reads ${esc(READS[o.label] || o.label || 'unknown')}` : 'no independent check'
  const pct = Number.isFinite(o.conf) ? ` · ${Math.round(o.conf * 100)} %` : ''
  return `<p class="model second">Second opinion (${esc(name)}): <b>${verdict}</b>${pct}</p>`
}

// UNSURE routes with a vision-model note (MODELS-VIS-1): advisory text for the officer, never a verdict.
export function routeNotes(v) {
  const rs = (v.routes || []).map((f) => f.properties).filter((r) => r.verdict === 'UNSURE' && r.triage_note)
  if (!rs.length) return ''
  return `<h3>Routes to check <small>${rs.length}</small></h3>${rs.map((r) => `<div class="card vlm"><p class="dt"><b>${esc(r.id)} · UNSURE${r.conf != null ? ` ${Number(r.conf).toFixed(2)}` : ''}</b>${r.label ? ` <span class="tg">${esc(r.label)}</span>` : ''}</p>
    <p class="vnote"><em>VLM note (SmolVLM-500M, advisory)</em>“${esc(r.triage_note)}”</p></div>`).join('')}`
}

export function decisionCards(v) {
  const reqs = v.assignment?.evacuation_requests || []
  let waiting = 0
  const html = reqs.map((r) => {
    const p = v.byId[r.place] || {}
    const last = v.lastDecision[r.place]
    const env = lastEnv(v.events, r.place)
    const reading = proofOf(env)
    // The node's reasons, when present, already say why; the engine's reason word would repeat them.
    const proof = [
      `${esc(r.place)} ${esc(p.status || 'unusable')}`,
      reading ? esc(reading) : esc(reasonText(r.reason, p)),
      env && hmz(env.rx_ts),
      esc(truthOf(p) || ''),
    ].filter(Boolean).join(' · ')
    let foot
    if (last?.action === 'approve') {
      foot = `<p class="done">Approved ${when(last.ts)}<small>On ${dtg(last.engine_generated_at)} data. Send the order through ISU channels.</small></p>`
    } else {
      if (!last) waiting++
      const held = last?.action === 'hold' ? `<p class="done">Held ${when(last.ts)}<small>On ${dtg(last.engine_generated_at)} data. You can still approve.</small></p>` : ''
      const err = v.decisionError?.place === r.place ? `<p class="note warn">${esc(v.decisionError.msg)}</p>` : ''
      const busy = v.pending === r.place ? ' disabled' : ''
      foot = !v.write ? `${held}<p class="quiet wait">Waiting for an officer.</p>` : `${held}${err}<div class="btns">
        <button class="pri" data-act="approve" data-place="${esc(r.place)}" data-reason="${esc(r.reason)}"${busy}>Approve evacuation</button>
        ${last?.action === 'hold' ? '' : `<button data-act="hold" data-place="${esc(r.place)}" data-reason="${esc(r.reason)}"${busy}>Hold</button>`}
      </div>`
    }
    const occ = p.occupancy != null ? `${p.occupancy} inside` : 'occupancy unknown'
    return `<div class="card"><div class="dt"><b>Evacuation request · ${esc(r.place)}</b><span>${esc(occ)}</span></div>
      <p class="proof"><em>PROOF</em><span>${proof}</span></p>${foot}</div>`
  }).join('')
  return { html, waiting }
}

const WHAT = {
  shelter_env: 'shelter air and sensors', shelter_status: 'shelter occupancy', node_silent: 'node went silent',
  road_blocked: 'road blocked', passage_confirmed: 'passage confirmed', gnss_interference: 'GNSS interference', heartbeat: 'node health',
}
const READS = { real_event: 'a real event', sensor_fault: 'a sensor fault', normal: 'normal', unknown: 'unclear' }
const DONE = { confirm: 'confirmed real', fault: 'marked sensor fault', dismiss: 'dismissed' }

// Escalations the local model could not settle on its own (NODES-1 #13/#15). Nothing marked with an
// esc_id is acted on until the officer decides. The three answers carry equal weight on purpose:
// the model's reading is shown as text, never pre-selected, so the console does not nudge agreement.
export function escalationCards(v) {
  const pending = v.escalations.filter((e) => !v.escDecided[e.id])
    .sort((a, b) => (b.event?.assess?.severity ?? 0) - (a.event?.assess?.severity ?? 0) || String(b.rx_ts).localeCompare(String(a.rx_ts)))
  const cards = pending.map((e) => {
    const ev = e.event || {}
    const a = ev.assess || {}
    const busy = v.pending === e.id ? ' disabled' : ''
    const err = v.decisionError?.place === e.id ? `<p class="note warn">${esc(v.decisionError.msg)}</p>` : ''
    // assess.conf is the model's vote share for sensor readings only; other event types are judged by rule.
    const votes = ev.type === 'shelter_env' && a.conf != null ? ` · ${Math.round(a.conf * 100)} % of model votes` : ''
    return `<div class="card esc"><div class="dt"><b>${esc(ev.node)} · ${esc(WHAT[ev.type] || String(ev.type).replaceAll('_', ' '))}</b><span>${hmz(e.rx_ts)}</span></div>
      <p class="model">Model reads <b>${esc(READS[a.label] || a.label || 'unknown')}</b> · severity ${esc(a.severity ?? '–')}/5${votes}</p>${secondLine(v.second?.[e.id])}
      <p class="proof"><em>PROOF</em><span>${esc((a.reasons || []).join(' · ') || 'no reasons given')}</span></p>${err}
      ${!v.write ? '<p class="quiet wait">Waiting for an officer.</p></div>' : `<div class="btns three">
        <button data-esc="confirm" data-id="${esc(e.id)}"${busy}>Real event</button>
        <button data-esc="fault" data-id="${esc(e.id)}"${busy}>Sensor fault</button>
        <button data-esc="dismiss" data-id="${esc(e.id)}"${busy}>Nothing</button>
      </div></div>`}`
  }).join('')
  const log = Object.values(v.escDecided).sort((a, b) => String(b.ts).localeCompare(String(a.ts)))
  const logHtml = log.length
    ? `<details class="olog"><summary>Officer log <span>${log.length}</span>${CHEV_DOWN}</summary>${log.slice(0, 8).map((d) => `<p><b>${esc(d.id.split('-')[0])}</b> ${esc(DONE[d.decision] || d.decision)}${d.overruled ? ' · overruled the model' : ''}<small>${when(d.ts)} · ${esc(d.officer || '')}</small></p>`).join('')}</details>`
    : ''
  const foot = v.escalations.length ? '<p class="fine">Model trained on synthetic data and officer decisions.</p>' : ''
  return { html: cards + logHtml + foot, waiting: pending.length }
}

// ---------------------------------------------------------------- Shelters tab
function gauge(p) {
  const lo = Math.min(p.margin_h_low, GAUGE_MAX_H)
  const hi = Math.min(p.margin_h_high, GAUGE_MAX_H)
  const cls = p.status === 'unusable' ? ' x' : p.freshness !== 'LIVE' ? ' est' : ''
  const c = p.freshness === 'STALE' && p.status !== 'unusable' ? 'var(--ink)' : STATUS[p.status]?.c
  return `<div class="g${cls}" style="--lo:${lo};--hi:${hi};--c:${c}" aria-hidden="true"><i>${hours(p.margin_h_low)}</i></div>`
}

function budget(p, assigned) {
  const cap = p.capacity || 0
  if (!cap) return ''
  const pct = (n) => `${Math.max(0, Math.min(100, (n / cap) * 100)).toFixed(2)}%`
  const a = Math.min(assigned, cap - (p.occupancy || 0))
  let segs
  let text
  if (p.occupancy == null) {
    segs = `<span class="a" style="width:${pct(a)}"></span><span class="u" style="width:${pct(cap - a)}"></span>`
    text = `? + ${assigned} / ${cap}`
  } else {
    segs = `<span class="o" style="width:${pct(p.occupancy)}"></span><span class="a" style="width:${pct(a)}"></span>`
    text = p.occupancy >= cap ? `${p.occupancy} / ${cap} FULL` : assigned ? `${p.occupancy} + ${assigned} / ${cap}` : `${p.occupancy} / ${cap}`
  }
  const x = p.status === 'unusable' ? ' x' : ''
  return `<div class="bud"><div class="bar${x}" role="img" aria-label="${esc(text)}">${segs}</div><span>${esc(text)}</span></div>`
}

function chips(p, v) {
  const s = STATUS[p.status] || { c: 'var(--ink)', t: String(p.status).toUpperCase() }
  const alarm = v.alarm[p.id] && p.status !== 'unusable'
  const out = [p.status === 'unusable' || alarm ? `<span class="st x"><i></i>${alarm ? 'CHECK' : s.t}</span>` : `<span class="st" style="--c:${s.c}"><i></i>${s.t}</span>`]
  if (p.freshness === 'STALE') out.push(`<span class="st stale"><i></i>STALE${v.staleMin[p.id] != null ? ` ${v.staleMin[p.id]} MIN` : ''}</span>`)
  else if (p.freshness === 'ESTIMATED') out.push('<span class="st"><i style="--c:var(--ink-3)"></i>ESTIMATED</span>')
  return out.join('')
}

function shelterNotes(p, v) {
  const notes = []
  if (v.alarm[p.id] && p.status !== 'unusable') notes.push(`sensor over its alarm line: ${v.alarm[p.id]}; engine still says ${p.status}`)
  if (p.status_reason && p.status_reason !== 'stale_feed') notes.push(reasonText(p.status_reason, p))
  if (p.occupancy != null && p.occupancy >= p.capacity) notes.push('no room for arrivals')
  if (v.pendingPlaces.has(p.id)) notes.push('evacuation awaiting your approval')
  if (v.escNodes.has(p.id)) notes.push('sensor alert waits for your check')
  return notes
}

function shelterRow(p, v) {
  const flows = v.flowsTo[p.id] || []
  const assigned = flows.reduce((n, f) => n + f.people, 0)
  const notes = shelterNotes(p, v)
  const pend = v.pendingPlaces.has(p.id) || v.escNodes.has(p.id)
  // one line only: what is wrong, else who is coming
  const loc = (v.findings[p.id] || []).find((x) => x.sev !== 'NOTE' && !x.override)
  const locLine = loc ? `<p class="note warn">Location · ${esc(loc.sev)}: ${esc(loc.text)}</p>` : ''
  const line = locLine + (notes.length ? `<p class="note${pend ? ' warn' : ''}">${esc(notes.join(' · '))}</p>`
    : flows.length ? `<p class="note">${esc(flows.map((f) => `${who(f.block)} ${f.people}`).join(' · '))} arriving · ${esc(flows.map((f) => Math.round(f.walk_min ?? 0)).join('–'))} min</p>` : '')
  return `<div class="row-s" role="button" tabindex="0" data-sel="${esc(p.id)}" data-k="row:${esc(p.id)}" aria-label="Open ${esc(p.id)} analysis">
    ${gauge(p)}<div>
    <div class="rh"><b>${esc(p.id)}</b>${chips(p, v)}<span class="tg">${esc(truthOf(p))}</span><span class="mg">${margin(p.margin_h_low, p.margin_h_high)}${p.confidence === 'low' && p.status !== 'unusable' ? ' <small>low conf.</small>' : ''}</span></div>
    ${budget(p, assigned)}${line}</div>
    <svg class="open" width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg></div>`
}

export function unassignedRows(v) {
  return (v.assignment?.flows || [])
    .filter((f) => !f.place)
    .map((f) => `<div class="un"><i></i><b>Unassigned · ${f.people} people</b><span>${esc(who(f.block))}</span><small>${esc((f.reason || '').replace(/^unassigned:\s*/, ''))}</small></div>`)
    .join('')
}

export function shelterList(v) {
  const rows = v.places.filter((p) => p.kind === 'shelter')
  if (!rows.length) return '<p class="quiet">No shelters in the engine output.</p>'
  // worst first: unusable, then degraded/stale, then ok
  const rank = (p) => (p.status === 'unusable' ? 0 : p.status === 'degraded' || p.freshness === 'STALE' ? 1 : 2)
  const sorted = [...rows].sort((a, b) => rank(a) - rank(b) || a.margin_h_low - b.margin_h_low)
  return `${unassignedRows(v)}<p class="legend">Staff 0–12 h<i class="k o"></i>inside<i class="k a"></i>assigned<i class="k u"></i>unknown</p>
    ${sorted.map((p) => shelterRow(p, v)).join('')}`
}

// One sensor field over time, only when the node reported it at least twice.
const FIELDS = [
  { id: 'occ', title: 'People inside', src: 'staff tally · LD2410 radar', unit: '', type: 'shelter_status', get: (e, p) => (e.space_left != null ? (e.capacity ?? p.capacity) - e.space_left : null),
    lines: (p) => (p.capacity ? [{ y: p.capacity, label: `capacity ${p.capacity}`, kind: 'info' }] : []), min: 0, stepped: true },
  { id: 'co', title: 'CO', src: 'ZE03 electrochemical', unit: 'ppm', type: 'shelter_env', get: (e) => e.co_ppm,
    lines: () => [{ y: 30, label: 'warn 30', kind: 'warn' }, { y: 50, label: 'alarm 50', kind: 'alarm' }], min: 0, mark: true },
  { id: 'co2', title: 'CO₂', src: 'no CO₂ sensor on the kit', unit: 'ppm', type: 'shelter_env', get: (e) => e.co2_ppm, lines: () => [{ y: 1500, label: 'warn 1,500', kind: 'warn' }], min: 0, mark: true },
  { id: 'temp', title: 'Temperature', src: 'PMS5003T', unit: '°C', type: 'shelter_env', get: (e) => e.temp_c, lines: () => [] },
  { id: 'pm25', title: 'PM2.5', src: 'PMS5003T laser', unit: 'µg/m³', type: 'shelter_env', get: (e) => e.pm25, lines: () => [{ y: 150, label: 'smoke 150', kind: 'warn' }], min: 0 },
  { id: 'batt', title: 'Battery', src: 'node supply', unit: '%', type: 'heartbeat', get: (e) => e.batt_pct, lines: () => [{ y: 25, label: 'swap 25 %', kind: 'warn' }], min: 0 },
]

export function sensorSeries(events, p) {
  const ev = events.filter((e) => e.node === p.id && e.rx_ts).sort(byTime)
  return FIELDS.map((f) => ({
    ...f,
    points: ev.filter((e) => e.type === f.type).map((e) => ({ t: Date.parse(e.rx_ts), y: f.get(e, p), ev: e })).filter((x) => x.y != null),
    lines: f.lines(p),
  })).filter((s) => s.points.length >= 2)
}

const LATEST = [
  ['co_ppm', (x) => `CO ${x} ppm`], ['co2_ppm', (x) => `CO₂ ${x} ppm`], ['temp_c', (x) => `${x} °C`], ['rh', (x) => `${x} % RH`],
  ['pm25', (x) => `PM2.5 ${x}`], ['gas', (x) => (x ? 'MQ gas high' : null)], ['gas_alarm', (x) => (x ? 'gas detector tripped' : null)],
  ['smoke', (x) => (x ? 'smoke' : null)], ['water', (x) => (x ? 'water' : null)], ['door', (x) => `door ${x}`], ['power', (x) => `power ${x}`],
  ['presence', (x) => `presence ${x}`],
]

function nodeEventLine(e, v) {
  const a = e.assess || {}
  const what = WHAT[e.type] || String(e.type).replaceAll('_', ' ')
  const read = a.label && a.label !== 'normal' ? ` · reads ${READS[a.label] || a.label}${a.severity ? ` ${a.severity}/5` : ''}` : ''
  const d = e.esc_id && v.escDecided[e.esc_id]
  const officer = e.esc_id ? (d ? ` · officer: ${DONE[d.decision] || d.decision}` : ' · waits for officer') : ''
  return `<li><span class="t">${hmz(e.rx_ts)}</span><span><b>${esc(what)}</b>${esc(read + officer)}${a.reasons?.length ? `<small>${esc(a.reasons.join(' · '))}</small>` : ''}</span></li>`
}

const EXPAND = '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
// A chart card. Over its alarm line: red border and ALARM; over warn: yellow border and WARN (never colour alone).
function chartFig(s) {
  const last = s.points[s.points.length - 1]
  const lvl = levelOf(s)
  const word = lvl === 'crit' ? '<em class="lvl crit">ALARM</em>' : lvl === 'warn' ? '<em class="lvl warn">WARN</em>' : ''
  return `<figure class="ch${lvl ? ` ${lvl}` : ''}"><figcaption>${esc(s.title)}${s.src ? `<i class="src">${esc(s.src)}</i>` : ''} <b>${esc(last.y)}${s.unit ? ` ${esc(s.unit)}` : ''}</b>${word}<small>${hmz(last.ev.rx_ts)}</small>
    <button type="button" class="ch-x" data-chart-full="${esc(s.id)}" aria-label="Open ${esc(s.title)} full screen" title="Full screen">${EXPAND}</button></figcaption><div class="cw"><canvas data-series="${s.id}" role="img" aria-label="${esc(s.title)} over time, last ${esc(last.y)} ${esc(s.unit)}"></canvas></div></figure>`
}

export function shelterDetail(v, id) {
  const p = v.byId[id]
  if (!p) return { html: '<p class="quiet">This shelter is no longer in the engine output.</p>', series: [] }
  const flows = v.flowsTo[p.id] || []
  const assigned = flows.reduce((n, f) => n + f.people, 0)
  const ev = v.events.filter((e) => e.node === p.id && e.rx_ts).sort(byTime)
  const series = sensorSeries(v.events, p)
  const env = [...ev].reverse().find((e) => e.type === 'shelter_env')
  const latest = env ? LATEST.map(([k, f]) => (env[k] != null ? f(env[k]) : null)).filter(Boolean).join(' · ') : ''
  const waits = (v.pendingPlaces.has(p.id) ? 1 : 0) + v.escalations.filter((e) => e.event?.node === p.id && !v.escDecided[e.id]).length
  const notable = ev.filter((e) => (e.assess && e.assess.label !== 'normal') || e.type === 'node_silent' || e.type === 'node_back').slice(-6).reverse()
  const node = nodeHealth(v).find((n) => n.id === p.id)
  const charts = series.map(chartFig).join('')
  const table = ev.length
    ? `<details class="tbl"><summary>All readings <span>${ev.length}</span>${CHEV_DOWN}</summary><table><thead><tr><th>Time</th><th>Type</th><th>Values</th></tr></thead><tbody>${[...ev].reverse().map((e) => `<tr><td>${hmz(e.rx_ts)}</td><td>${esc(WHAT[e.type] || e.type)}</td><td>${esc(LATEST.map(([k, f]) => (e[k] != null ? f(e[k]) : null)).filter(Boolean).concat(e.space_left != null ? [`${e.space_left} places left`] : [], e.batt_pct != null ? [`battery ${e.batt_pct} %`] : []).join(' · ') || '–')}</td></tr>`).join('')}</tbody></table></details>`
    : ''
  const html = `<div class="det">
    <button type="button" class="back" data-back data-k="back">${CHEV_LEFT}All shelters</button>
    <div class="dh"><b>${esc(p.id)}</b>${chips(p, v)}<span class="tg">${esc(truthOf(p))}</span></div>
    <p class="nm">${esc(p.name || '')}</p>
    <div class="dg">${gauge(p)}<div>
      <p class="big">${margin(p.margin_h_low, p.margin_h_high)} <small>time left · ${esc(p.confidence || '–')} confidence</small></p>
      ${budget(p, assigned)}
      ${shelterNotes(p, v).length ? `<p class="note${waits ? ' warn' : ''}">${esc(shelterNotes(p, v).join(' · '))}</p>` : ''}
    </div></div>
    ${locationChecks(p, v)}
    ${waits ? `<button type="button" class="jump" data-tab="decide">${waits} ${waits === 1 ? 'decision waits' : 'decisions wait'} in Decide</button>` : ''}
    ${flows.length ? `<h3>Assigned here</h3>${weatherLine(v.assignment?.weather)}${flows.map((f) => `<div class="as"><p>${esc(who(f.block))} · ${f.people} people${f.walk_min != null ? ` · ${Math.round(f.walk_min)} min walk` : ''}</p><small>${esc(f.reason || '')}</small>${condList(f.conditions)}</div>`).join('')}` : ''}
    <h3>Sensors ${env ? `<small>latest ${hmz(env.rx_ts)}</small>` : ''}</h3>
    ${latest ? `<p class="kv">${esc(latest)}</p>` : ''}
    ${charts || (ev.length ? '<p class="quiet">Too few readings for a trend.</p>' : `<p class="quiet">No node readings. Engine estimate (${esc(truthOf(p))}).</p>`)}
    ${notable.length ? `<h3>Node events</h3><ul class="evl">${notable.map((e) => nodeEventLine(e, v)).join('')}</ul>` : ''}
    ${table}
    ${node ? `<h3>Node health</h3>${nodeRow(node, true)}` : ''}
  </div>`
  return { html, series }
}

const OVR_CODES = [
  ['checked_on_site', 'Checked on site'], ['coordinates_verified', 'Coordinates verified'],
  ['no_alternative', 'No alternative within reach'], ['other', 'Other (write it)'],
]

// Each finding names its severity in words, its value and limit, and where it comes from. An override keeps the
// finding visible with the officer's reason and its expiry; a medical post inside the cordon accepts only "casualty
// collection point".
function locationChecks(p, v) {
  const list = v.findings[p.id]
  if (!list) return '<h3>Location checks</h3><p class="quiet">Loading the map data for the checks…</p>'
  const rows = list.map((x) => {
    const key = `${p.id}|${x.rule}`
    let tail = ''
    if (x.override) {
      tail = `<small>Overridden by ${esc(x.override.officer)}: ${esc((OVR_CODES.find(([c]) => c === x.override.code) || [, x.override.code === 'casualty_collection_point' ? 'Casualty collection point' : x.override.code])[1])}${x.override.reason ? `, ${esc(x.override.reason)}` : ''} · until ${dtg(x.override.expires)} (${hm(x.override.expires)} local)</small>`
    } else if (x.sev !== 'NOTE' && v.ovrOpen === key) {
      const codes = x.overridable === 'ccp' ? [['casualty_collection_point', 'Casualty collection point']] : OVR_CODES
      const err = v.decisionError?.place === key ? `<p class="note warn">${esc(v.decisionError.msg)}</p>` : ''
      tail = `<form class="ovrf" data-ovr-form="${esc(key)}"><select name="code" aria-label="Reason">${codes.map(([c, t]) => `<option value="${c}">${esc(t)}</option>`).join('')}</select>
        <input name="text" maxlength="200" placeholder="Details (needed for Other)" aria-label="Details">
        <div class="btns"><button class="pri" type="submit">Override for 24 h</button><button type="button" data-ovr-cancel>Cancel</button></div>${err}</form>`
    } else if (x.sev !== 'NOTE' && v.write) {
      tail = `<button type="button" class="ovr" data-ovr="${esc(key)}">Override with a reason</button>`
    }
    return `<li class="${x.override ? 'done-o' : ''}"><b class="sev s-${x.sev.toLowerCase()}">${x.sev}${x.override ? ' · overridden' : ''}</b><span>${esc(x.text)}<small>${esc(x.source)}</small>${tail}</span></li>`
  }).join('')
  return `<h3>Location checks</h3>${rows ? `<ul class="chk">${rows}</ul>` : '<p class="quiet">No location rule fired. The map data may be incomplete.</p>'}
    <p class="fine">Rules: map area, water, cordon, roads, duplicates, node position. Thresholds UNVERIFIED until ISU tunes them.</p>`
}

// ---------------------------------------------------------------- Nodes tab
const SENSORS = [[0x01, 'CO'], [0x02, 'radar'], [0x04, 'PMS'], [0x08, 'MQ-5'], [0x10, 'gas detector']]
const RESET = { 1: 'power on', 2: 'reset pin', 3: 'software', 4: 'panic', 5: 'interrupt watchdog', 6: 'task watchdog', 7: 'watchdog', 8: 'deep sleep', 9: 'brownout', 14: 'power glitch', 15: 'CPU lockup' }
const BAD_RESET = new Set([4, 5, 6, 7, 9, 14, 15])
const bits = (m) => SENSORS.filter(([b]) => m & b).map(([, n]) => n)

// Per node: last packet, battery, sensors (with any lost since an earlier heartbeat), last reset, silence.
export function nodeHealth(v) {
  const by = {}
  for (const e of [...v.events].sort(byTime)) {
    const n = (by[e.node] ||= { id: e.node, seen: 0 })
    if (e.auth !== 'gateway' && e.rx_ts) n.last = e.rx_ts
    if (e.type === 'heartbeat') {
      if (e.batt_pct != null) n.batt = e.batt_pct
      if (e.sensor_ok != null) { n.sensors = e.sensor_ok; n.seen |= e.sensor_ok }
      if (e.reset_reason != null) n.reset = e.reset_reason
    }
    if (e.type === 'node_silent') n.silent = e
    if (e.type === 'node_back') n.silent = null
  }
  return Object.values(by).map((n) => ({ ...n, kind: v.byId[n.id]?.kind === 'shelter' ? 'shelter' : v.byId[n.id]?.kind || 'route node', lost: n.sensors != null ? n.seen & ~n.sensors : 0 }))
}

function issues(n) {
  const out = []
  if (n.silent) out.push({ icon: 'silent', b: `${n.id} node silent`, s: n.silent.last_rx_ts ? `Last packet ${hmz(n.silent.last_rx_ts)}` : 'Not heard yet' })
  if (n.batt != null && n.batt < 25) out.push({ icon: 'batt', lvl: n.batt, b: `${n.id} battery ${n.batt} %`, s: 'Swap or charge' })
  if (n.sensors === 0 && n.kind === 'shelter') out.push({ icon: 'stale', b: `${n.id} no sensor reporting`, s: 'Check wiring and power to the sensors' })
  else if (n.lost) out.push({ icon: 'stale', b: `${n.id} sensor stopped: ${bits(n.lost).join(', ')}`, s: '' })
  if (BAD_RESET.has(n.reset)) out.push({ icon: 'stale', b: `${n.id} restarted after ${RESET[n.reset]}`, s: n.reset === 9 ? 'Check the battery or supply' : 'Needs a technician' })
  return out
}

function nodeRow(n, inline = false) {
  const sens = n.sensors == null ? '–' : n.sensors === 0x1f ? 'all 5 OK' : n.sensors === 0 ? 'none reporting' : bits(n.sensors).join(', ')
  return `<div class="nrow${inline ? ' inline' : ''}"${!inline && n.kind !== 'route node' ? ` role="button" tabindex="0" data-sel="${esc(n.id)}" data-k="node:${esc(n.id)}"` : ''}>
    <b>${esc(n.id)}</b><span class="kind">${esc(n.kind)}</span>
    <span>${n.silent ? '<em>silent</em>' : n.last ? hmz(n.last) : '–'}</span>
    <span>${n.batt != null ? `${n.batt} %` : '–'}</span>
    <span class="sens">${esc(sens)}</span>
    <span>${n.reset != null ? esc(RESET[n.reset] || `reset ${n.reset}`) : '–'}</span></div>`
}

// The Nodes tab is a list: every shelter with a sensor node, worst first. ALARM (red) when a sensor reads a
// hazard, WARNING (amber) when something needs a look (CO over the warn line, MQ-5 high, smoke-level PM2.5, the
// node silent, a sensor stopped, low battery), OK otherwise. One short reason; the shelter's charts are one click away.
export function nodesTab(v) {
  const rows = nodeHealth(v).filter((n) => n.kind === 'shelter').map((n) => {
    const env = v.events.filter((e) => e.node === n.id && e.type === 'shelter_env').sort(byTime).pop() || {}
    const p = v.byId[n.id]
    let lvl = 'ok'
    let why = []
    if (v.alarm[n.id]) { lvl = 'bad'; why.push(v.alarm[n.id]) }
    if (env.co_ppm >= 30 && !v.alarm[n.id]?.startsWith('CO')) why.push(`CO ${env.co_ppm} ppm`)
    if (env.gas) why.push('MQ-5 gas high')
    if (env.pm25 >= 150) why.push(`PM2.5 ${env.pm25}`)
    if (n.silent) why.push('node silent')
    if (n.sensors === 0) why.push('no sensor reporting')
    else if (n.lost) why.push(`${bits(n.lost).join(', ')} stopped`)
    if (n.batt != null && n.batt < 25) why.push(`battery ${n.batt} %`)
    if (BAD_RESET.has(n.reset)) why.push(`restarted (${RESET[n.reset]})`)
    if (p?.freshness === 'STALE' && !n.silent) why.push('feed stale')
    if (lvl === 'ok' && why.length) lvl = 'warn'
    return { n, lvl, why: why.length ? why.slice(0, 2).join(' · ') : 'all sensors normal' }
  }).sort((x, y) => ({ bad: 0, warn: 1, ok: 2 })[x.lvl] - ({ bad: 0, warn: 1, ok: 2 })[y.lvl] || x.n.id.localeCompare(y.n.id))
  const WORD = { bad: 'ALARM', warn: 'WARNING', ok: 'OK' }
  const list = rows.length
    ? `<ul class="slist">${rows.map((r) => `<li><button type="button" class="srow lvl-${r.lvl}" data-sel="${esc(r.n.id)}" data-k="node:${esc(r.n.id)}">
        <b>${esc(r.n.id)}</b><span class="lv">${WORD[r.lvl]}</span><span class="why">${esc(r.why)}</span><small>${r.n.last ? hmz(r.n.last) : '–'}</small></button></li>`).join('')}</ul>`
    : '<p class="quiet">No shelter has a sensor node in this event log.</p>'
  // Road reports from route nodes (#18): applied ones close streets on the map; one that could not be placed on a
  // real street is listed with its reason, so the officer checks it instead of trusting a silent map.
  const nc = v.nodeClosures || {}
  const rej = nc.rejected || []
  const roads = (nc.accepted?.length || rej.length) ? `<h3>Road reports <small>${(nc.accepted?.length || 0) + rej.length}</small></h3>
    ${nc.accepted?.length ? `<p class="note">On the map: ${esc(nc.accepted.join(' · '))}</p>` : ''}
    ${rej.length ? `<ul class="slist">${rej.map((r) => `<li><div class="srow wrap lvl-warn"><b>${esc(r.segment || r.node || '?')}</b><span class="lv">NOT APPLIED</span><span class="why">${esc(String(r.type || '').replace('_', ' '))} · ${esc(r.reason || '')}</span><small>${r.rx_ts ? hmz(r.rx_ts) : '–'}</small></div></li>`).join('')}</ul>` : ''}` : ''
  const count = rows.filter((r) => r.lvl !== 'ok').length + rej.length
  return { html: `<h3>Shelters with sensors <small>${rows.length}</small></h3>${list}${roads}`, count, series: [] }
}

// ---------------------------------------------------------------- officer register (create, bind, retire)
const KINDS = { shelter: 'Shelter', medical_tent: 'Medical post' }
const mask = (phone, open) => (!phone ? '–' : open ? phone : `•••• ${phone.replace(/\D/g, '').slice(-3)}`)

export function addButton(v) {
  if (v.adding || !v.write) return ''
  return `<div class="addbar"><button type="button" class="pri small" data-add="shelter">Add a shelter</button>${v.coordinator ? '<button type="button" class="small" data-add="medical_tent">Add a medical post</button>' : ''}</div>`
}

// Quick add first (name, pin, capacity, phone); the full register sits behind one disclosure.
export function addForm(v) {
  const a = v.adding
  if (!a) return ''
  if (a.lon == null) {
    return `<div class="card add"><b>${KINDS[a.kind]}: click the map where the entrance is</b><p class="fine">Esc or Cancel to stop.</p><div class="btns"><button type="button" data-add-cancel>Cancel</button></div></div>`
  }
  const med = a.kind === 'medical_tent'
  const checks = (v.addFindings || []).map((x) => `<li><b class="sev s-${x.sev.toLowerCase()}">${x.sev}</b><span>${esc(x.text)}</span></li>`).join('')
  const err = v.addError ? `<p class="note warn">${esc(v.addError)}</p>` : ''
  return `<form class="card add" data-add-form>
    <b>${a.site ? `Approve site ${esc(a.site)} as a ${KINDS[a.kind].toLowerCase()}` : `New ${KINDS[a.kind].toLowerCase()}`} · ${a.lat.toFixed(5)}, ${a.lon.toFixed(5)}</b>
    ${a.site ? `<p class="note">From candidate ${esc(a.site)} (${esc(a.suitability)})${a.override ? ` · approved before the drone check: ${esc(a.override.replaceAll('_', ' '))}` : ''}. Add the on-site phone to finish.</p>` : ''}
    <label>Name<input name="name" required maxlength="80"${a.site ? ` value="Site ${esc(a.site)}"` : ''} placeholder="${med ? 'PMA Faleza' : 'Școala 24, basement'}"></label>
    <div class="two"><label>${med ? 'Stretcher places' : 'Capacity (people)'}<input name="capacity" required inputmode="numeric" pattern="[0-9]{1,4}"${a.capacity ? ` value="${a.capacity}"` : ''}></label>
      <label>On-site phone<input name="phone" required inputmode="tel" placeholder="+40 7xx xxx xxx"></label></div>
    ${med ? `<label>Use<select name="function"><option value="post">Advanced medical post</option><option value="ccp">Casualty collection point (may sit in the cordon)</option></select></label>` : ''}
    <details class="more-f"><summary>Full register (optional)</summary>
      ${med ? '<label>Ambulance access<input name="ambulance_access" maxlength="60" placeholder="turning loop on Str. ..."></label>' : `
      <div class="two"><label>Type<select name="type"><option value="">–</option><option value="basement">Basement under a block</option><option value="purpose_built">Purpose-built</option><option value="underground">Underground</option><option value="other">Other</option></select></label>
        <label>Exits<input name="exits" inputmode="numeric" pattern="[0-9]{1,2}"></label></div>
      <div class="two"><label>Area (m²)<input name="area_m2" inputmode="numeric" pattern="[0-9]{1,6}"></label>
        <label>Last inspection<input name="last_inspection" placeholder="2025-10 or never"></label></div>
      <div class="two"><label>Key holder<input name="keyholder" maxlength="60"></label><label>Second phone<input name="phone2" inputmode="tel"></label></div>
      <div class="two"><label>Open hours<input name="hours" maxlength="40" placeholder="24/7, or key in 15 min"></label>
        <label>Step-free access<select name="step_free"><option value="">–</option><option value="yes">Yes</option><option value="no">No</option></select></label></div>
      <label>Power<select name="power"><option value="">–</option><option value="grid">Grid</option><option value="generator">Generator</option><option value="none">None</option></select></label>`}
    </details>
    <label>Entered by<input name="by" maxlength="60" placeholder="your name"></label>
    ${checks ? `<p class="lbl">Location checks</p><ul class="chk">${checks}</ul>` : '<p class="fine">No location rule fired for this pin.</p>'}
    ${err}<div class="btns"><button class="pri" type="submit"${v.pending === 'add' ? ' disabled' : ''}>Save · OFFICER ENTRY</button><button type="button" data-add-cancel>Cancel</button></div>
  </form>`
}

export function registryList(v) {
  const rows = v.reg.places.filter((p) => !v.byId[p.id])
  if (!rows.length) return ''
  return `<h3>Officer-added <small>UNVERIFIED · not in the engine's assignment yet</small></h3>${rows.map((p) => {
    const f = (v.findings[p.id] || []).find((x) => x.sev !== 'NOTE' && !x.override)
    return `<div class="row-r" role="button" tabindex="0" data-sel="${esc(p.id)}" data-k="row:${esc(p.id)}">
      <b>${esc(p.id)}</b><span class="rn">${esc(p.name)}<small>${KINDS[p.kind]} · ${p.capacity} ${p.kind === 'shelter' ? 'people' : 'stretchers'}${p.function === 'ccp' ? ' · casualty collection point' : ''}</small></span><span class="tg">OFFICER ENTRY</span>
      ${f ? `<p class="note warn">Location · ${esc(f.sev)}: ${esc(f.text)}</p>` : ''}</div>`
  }).join('')}`
}

export function registryDetail(v, id) {
  const p = v.reg.places.find((x) => x.id === id)
  if (!p) return null
  const c = v.reg.contacts[id] || {}
  const open = v.reveal === id
  const row = (k, val) => (val == null || val === '' ? '' : `<div><dt>${k}</dt><dd>${val}</dd></div>`)
  const retireErr = v.decisionError?.place === `retire:${id}` ? `<p class="note warn">${esc(v.decisionError.msg)}</p>` : ''
  return `<div class="det">
    <button type="button" class="back" data-back data-k="back"><svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>All shelters</button>
    <div class="dh"><b>${esc(p.id)}</b><span class="tg">OFFICER ENTRY</span><span class="tg">UNVERIFIED</span></div>
    <p class="nm">${esc(p.name)} · ${KINDS[p.kind]}${p.function === 'ccp' ? ' · casualty collection point' : ''}</p>
    <p class="note">Not in the engine's assignment yet: no time margin or arrivals until ENGINE-1 reads the register.</p>
    <dl class="facts">
      ${row(p.kind === 'shelter' ? 'Capacity' : 'Stretchers', esc(p.capacity))}
      ${row('On-site phone', `${esc(mask(c.phone, open))} <button type="button" class="small" data-reveal="${esc(id)}">${open ? 'Hide' : 'Show for 15 s'}</button>`)}
      ${row('Key holder', c.keyholder ? `${esc(c.keyholder)}${c.phone2 ? ` · ${esc(mask(c.phone2, open))}` : ''}` : 'not recorded')}
      ${row('Type', esc(p.type))}${row('Exits', esc(p.exits))}${row('Area', p.area_m2 ? `${esc(p.area_m2)} m²` : null)}
      ${row('Open hours', esc(p.hours))}${row('Step-free', p.step_free == null ? null : p.step_free ? 'yes' : 'no')}${row('Power', esc(p.power))}
      ${row('Last inspection', esc(p.last_inspection))}${row('Ambulance access', esc(p.ambulance_access))}
      ${row('Entered', `${when(p.ts)} by ${esc(p.by)}`)}
    </dl>
    ${locationChecks(p, v)}
    <h3>Retire</h3>
    <form class="ovrf" data-retire="${esc(id)}"><input name="reason" required minlength="3" maxlength="200" placeholder="Why (closed, flooded, duplicate of S2...)"><div class="btns"><button type="submit">Retire ${esc(id)}</button></div>${retireErr}</form>
  </div>`
}

export function bindForm(v) {
  const err = v.decisionError?.place === 'bind' ? `<p class="note warn">${esc(v.decisionError.msg)}</p>` : ''
  const opts = v.places.filter((p) => p.kind === 'shelter').concat(v.reg.places.filter((p) => p.kind === 'shelter'))
  const binds = Object.entries(v.reg.binds)
  return `<details class="bindf"><summary>Bind a node to a shelter${CHEV_DOWN}</summary>
    <form class="card add" data-bind-form><div class="two"><label>Node id<input name="node_id" required inputmode="numeric" pattern="[0-9]{1,5}"></label>
      <label>Shelter<select name="place">${opts.map((p) => `<option value="${esc(p.id)}">${esc(p.id)} · ${esc(p.name || '')}</option>`).join('')}</select></label></div>
      <label>Installer<input name="installer" maxlength="60" placeholder="name"></label>
      <p class="fine">After install, run the door test: the node's first door event confirms the binding.</p>
      ${err}<div class="btns"><button class="pri" type="submit">Bind node</button></div></form>
    ${binds.length ? `<ul class="evl">${binds.map(([n, pl]) => `<li><span class="t">node ${esc(n)}</span><span><b>bound to ${esc(pl)}</b></span></li>`).join('')}</ul>` : ''}</details>`
}

// ---------------------------------------------------------------- candidate sites (SITE-1 screen, SITE-2 drone check)
const SITE_KIND = { shelter: 'Temporary shelter', medpoint: 'Medical post' }
const SITE_ORDER = { VERIFIED: 0, RANKED: 1, REJECTED: 2, EXCLUDED: 3 }
const SITE_OVR = [['no_drone_available', 'No drone available'], ['checked_on_site', 'Checked on site'], ['other', 'Other']]
const DRONE = droneSvg(18)
const srcTag = (k) => `<span class="src src-${k}">${SOURCES[k].t}</span>`

// The land assessment of one site: every risk the screen checks, its state as a word, and the source that checked it.
function landGrid(p) {
  const { rows, other } = landRows(p)
  return `<ul class="land" aria-label="Land assessment of ${esc(p.id)}">${rows.map((r) => `<li class="lr l-${r.state}">
      <span class="ls"><i aria-hidden="true"></i>${STATES[r.state]}</span>
      <span class="ln"><b>${esc(r.name)}</b><small>${esc(r.detail)}</small></span>
      <span class="lsrc">${r.src.map(srcTag).join('')}</span></li>`).join('')}</ul>
    ${other.length ? `<p class="why">${other.map(esc).join(' · ')}</p>` : ''}`
}

// The tab's head: what the land assessment is and how many sites each source has looked at.
function landHead(sites) {
  const used = sites.map((x) => sourcesUsed(x.properties))
  const n = (k) => used.filter((u) => u[k]).length
  const count = (st) => sites.filter((x) => x.properties.suitability === st).length
  const verdicts = [['VERIFIED', 'verified'], ['RANKED', 'in check'], ['REJECTED', 'rejected'], ['EXCLUDED', 'excluded']]
    .map(([s, t]) => count(s) && `${count(s)} ${t}`).filter(Boolean).join(' · ')
  return `<div class="card landhead">
    <p class="lbl">Land assessment</p>
    <p class="lh">Can people be sent to this ground? Every candidate site is checked for the hazard zone (cordon), flooding, terrain, air and fire, and an on-site look.</p>
    <div class="lsources">${['sat', 'drone', 'sensor'].map((k) => `<div class="lsrcbox">${srcTag(k)}<b>${n(k)}<small> / ${sites.length} sites</small></b><span>${esc(SOURCES[k].d)}</span></div>`).join('')}</div>
    <p class="fine">${sites.length} candidate sites · ${esc(verdicts)}</p></div>`
}

// What the drone has done for this site, in one line (the SITE-2 rule: check the site, drop a sensor, wait).
function droneLine(p) {
  if (p.suitability === 'EXCLUDED') return 'Not flown · ruled out by the screen'
  if (p.suitability === 'VERIFIED') return 'Drone check clear · drone sensor reported, settled'
  const r = (p.reasons || []).find((x) => /awaiting drone sensor|drone frame clear/.test(x))
  if (r) return /min left/.test(r) ? `Drone check clear · sensor settling (${r.match(/\d+ min left/)[0]})` : 'Drone check clear · waiting for the drone sensor'
  if ((p.reasons || []).includes('drone fix not authenticated')) return 'Flown, but the drone fix is not OSNMA-authenticated · fly again'
  if ((p.reasons || []).includes('drone sensor silent')) return 'Drone sensor went silent'
  if (p.suitability === 'REJECTED') return (p.reasons || []).find((x) => /drone/.test(x)) || 'Rejected after the drone check'
  return `Awaiting drone flight${p.drone_rank ? ` · #${p.drone_rank} in queue` : ''}`
}

export function sitesTab(v) {
  if (!v.sites.length) return '<p class="quiet">No candidate sites yet. SITE-1 writes them to <code>sites.geojson</code>.</p>'
  const sites = [...v.sites].sort((a, b) => SITE_ORDER[a.properties.suitability] - SITE_ORDER[b.properties.suitability]
    || (a.properties.rank ?? 99) - (b.properties.rank ?? 99) || a.properties.id.localeCompare(b.properties.id))
  const queue = v.sites.filter((x) => x.properties.drone_rank).sort((a, b) => a.properties.drone_rank - b.properties.drone_rank)
  const qHtml = queue.length ? `<p class="lbl sub">${DRONE} Drone queue</p><ol class="dq">${queue.map((x) => {
    const p = x.properties
    return `<li><button type="button" class="link" data-site-focus="${esc(p.id)}"><b>${esc(p.id)}</b> ${esc(SITE_KIND[p.kind] || p.kind)}</button><span>${esc(droneLine(p))}</span></li>`
  }).join('')}</ol>` : ''
  const cards = sites.map((x) => {
    const p = x.properties
    const st = p.suitability
    const meta = [p.capacity != null && `${p.capacity} ${p.kind === 'medpoint' ? 'stretchers' : 'people'}`, p.vikor_q != null && `Q ${p.vikor_q.toFixed(2)}`,
      (p.evidence || []).length && `evidence ${(p.evidence || []).join(' · ')}`].filter(Boolean).join(' · ')
    let act = ''
    if (v.write && st === 'VERIFIED') act = `<div class="btns"><button class="pri" data-site-approve="${esc(p.id)}">Approve site</button></div>`
    else if (v.write && st === 'RANKED') {
      act = v.siteOvr === p.id
        ? `<div class="ovrf"><select name="site_reason" aria-label="Reason">${SITE_OVR.map(([c, t]) => `<option value="${c}">${esc(t)}</option>`).join('')}</select>
           <div class="btns"><button class="pri" data-site-approve="${esc(p.id)}">Approve before the drone check</button><button type="button" data-site-ovr="${esc(p.id)}">Cancel</button></div></div>`
        : `<div class="btns"><button type="button" data-site-ovr="${esc(p.id)}">Approve with a reason</button></div>`
    }
    return `<div class="card site s-${st.toLowerCase()}">
      <div class="dt"><button type="button" class="link" data-site-focus="${esc(p.id)}"><b>${esc(p.id)} · ${esc(SITE_KIND[p.kind] || p.kind)}</b></button>
        <span class="stag">${st}${p.rank ? ` #${p.rank}` : ''}</span></div>
      <p class="drone">${DRONE}<span>${esc(droneLine(p))}</span></p>
      ${landGrid(p)}
      <p class="fine">${esc(meta)} <span class="tg">${esc(p.label || 'SCENARIO')}</span>${p.visibility === 'officer' ? ' <span class="tg">OFFICERS ONLY</span>' : ''}</p>
      ${act}</div>`
  }).join('')
  const cor = v.corridors.length ? `<p class="lbl sub">Supply corridors · couriers only</p>${weatherLine(v.corridorWeather || v.assignment?.weather)}${v.corridors.map((x) => {
    const c = x.properties
    return `<div class="corr"><p><b>${esc(c.id)}</b> ${esc(c.from)} → ${esc(c.to_name || c.to || 'none')}</p><span>${c.minutes != null ? `${Math.round(c.minutes)} min · ` : ''}${esc(c.status)}${c.unsure_segments ? ` · ${c.unsure_segments} unsure segment${c.unsure_segments > 1 ? 's' : ''}` : ''}</span>${condList(c.conditions)}</div>`
  }).join('')}` : ''
  return landHead(v.sites) + qHtml + cards + cor
}
