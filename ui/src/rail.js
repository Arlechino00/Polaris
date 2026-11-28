// Right rail: the decision waiting, the shelter rows (gauge staff + capacity budget), unassigned people, maintenance.
import { esc, hmz, hours, margin, reasonText, readingText, truthOf, when } from './fmt.js'

const STATUS = {
  ok: { c: 'var(--ok)', t: 'OK' },
  degraded: { c: 'var(--amb)', t: 'DEGRADED' },
  unusable: { c: 'var(--red)', t: 'UNUSABLE' },
}
const GAUGE_MAX_H = 12
const minutesBetween = (a, b) => Math.max(0, Math.round((new Date(b) - new Date(a)) / 60000))
const who = (block) => (block.startsWith('evac:') ? `${block.slice(5)} evacuees` : block)

// The newest shelter_env reading per node, for the proof row.
function lastEnv(events, node) {
  for (let i = events.length - 1; i >= 0; i--) if (events[i].node === node && events[i].type === 'shelter_env') return events[i]
  return null
}

export function decisionCards(v) {
  const reqs = v.assignment?.evacuation_requests || []
  if (!reqs.length) return { html: '', waiting: 0 }
  let waiting = 0
  const html = reqs.map((r) => {
    const p = v.byId[r.place] || {}
    const last = v.lastDecision[r.place]
    const env = lastEnv(v.events, r.place)
    const reading = readingText(env)
    const proof = [
      `${esc(r.place)} → ${esc(p.status || 'unusable')}`,
      esc(reasonText(r.reason, p)),
      reading && `${esc(reading)}, ${hmz(env.rx_ts)}`,
      esc(truthOf(p) || ''),
    ].filter(Boolean).join(' · ')
    let foot
    if (last?.action === 'approve') {
      foot = `<p class="done">Approved · logged ${when(last.ts)}<small>Console clock. On data from ${when(last.engine_generated_at)}. Send the order through ISU channels; this console sends nothing.</small></p>`
    } else {
      if (!last) waiting++
      const held = last?.action === 'hold' ? `<p class="done">Held · logged ${when(last.ts)}<small>Console clock. On data from ${when(last.engine_generated_at)}. You can still approve.</small></p>` : ''
      const err = v.decisionError?.place === r.place ? `<p class="note warn">${esc(v.decisionError.msg)}</p>` : ''
      const busy = v.pending === r.place ? ' disabled' : ''
      foot = `${held}${err}<div class="btns">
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

function shelterRow(p, v) {
  const s = STATUS[p.status] || { c: 'var(--ink)', t: String(p.status).toUpperCase() }
  const flows = v.flowsTo[p.id] || []
  const assigned = flows.reduce((n, f) => n + f.people, 0)
  const chips = [
    p.status === 'unusable'
      ? `<span class="st x"><i></i>${s.t}</span>`
      : `<span class="st" style="--c:${s.c}"><i></i>${s.t}</span>`,
  ]
  if (p.freshness === 'STALE') chips.push(`<span class="st stale"><i></i>STALE${v.staleMin[p.id] != null ? ` ${v.staleMin[p.id]} MIN` : ''}</span>`)
  else if (p.freshness === 'ESTIMATED') chips.push('<span class="st"><i style="--c:var(--ink-3)"></i>ESTIMATED</span>')
  const conf = p.confidence === 'low' && p.status !== 'unusable' ? ' <small>low confidence</small>' : ''
  const notes = []
  if (p.status_reason && p.status_reason !== 'stale_feed') notes.push(reasonText(p.status_reason, p))
  if (p.occupancy != null && p.occupancy >= p.capacity) notes.push('no room for arrivals')
  const pend = v.pendingPlaces.has(p.id) || v.escNodes.has(p.id)
  if (v.pendingPlaces.has(p.id)) notes.push('evacuation awaiting your approval')
  if (v.escNodes.has(p.id)) notes.push('sensor alert waits for your check')
  const asg = flows.map((f) => `<div class="as"><p>${esc(who(f.block))} → ${esc(p.id)} · ${f.people} people${f.walk_min != null ? ` · ${Math.round(f.walk_min)} min` : ''}</p><small>${esc(f.reason || '')}</small></div>`).join('')
  return `<div class="row-s${v.sel === p.id ? ' sel' : ''}" role="button" tabindex="0" data-sel="${esc(p.id)}" data-k="row:${esc(p.id)}" aria-pressed="${v.sel === p.id}">
    ${gauge(p)}<div>
    <div class="rh"><b>${esc(p.id)}</b>${chips.join('')}<span class="tg">${esc(truthOf(p))}</span><span class="mg">${margin(p.margin_h_low, p.margin_h_high)}${conf}</span></div>
    ${budget(p, assigned)}
    ${notes.length ? `<p class="note${pend ? ' warn' : ''}">${esc(notes.join(' · '))}</p>` : ''}
    ${asg}</div></div>`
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
    const conf = a.conf != null ? ` · ${Math.round(a.conf * 100)} % sure` : ''
    return `<div class="card esc"><div class="dt"><b>${esc(ev.node)} · ${esc(WHAT[ev.type] || String(ev.type).replaceAll('_', ' '))}</b><span>${hmz(e.rx_ts)}</span></div>
      <p class="model">Model reads <b>${esc(READS[a.label] || a.label || 'unknown')}</b> · severity ${esc(a.severity ?? '–')}/5${conf}<small>Local model trained on synthetic data plus officer decisions</small></p>
      <p class="proof"><em>PROOF</em><span>${esc((a.reasons || []).join(' · ') || 'no reasons given')}</span></p>${err}
      <div class="btns three">
        <button data-esc="confirm" data-id="${esc(e.id)}"${busy}>Real event</button>
        <button data-esc="fault" data-id="${esc(e.id)}"${busy}>Sensor fault</button>
        <button data-esc="dismiss" data-id="${esc(e.id)}"${busy}>Nothing</button>
      </div></div>`
  }).join('')
  const log = Object.values(v.escDecided).sort((a, b) => String(b.ts).localeCompare(String(a.ts))).slice(0, 3)
  const logHtml = log.length
    ? `<div class="olog"><p class="lbl">Officer log</p>${log.map((d) => `<p><b>${esc(d.id.split('-')[0])}</b> ${esc(DONE[d.decision] || d.decision)}${d.overruled ? ' · overruled the model' : ''}<small>${when(d.ts)} · ${esc(d.officer || '')}</small></p>`).join('')}</div>`
    : ''
  return { html: cards + logHtml, waiting: pending.length }
}

export function shelterRows(v) {
  const rows = v.places.filter((p) => p.kind === 'shelter')
  if (!rows.length) return '<p class="quiet">No shelters in the engine output.</p>'
  return rows.map((p) => shelterRow(p, v)).join('')
}

export function unassignedRows(v) {
  return (v.assignment?.flows || [])
    .filter((f) => !f.place)
    .map((f) => `<div class="un"><i></i><b>Unassigned · ${f.people} people</b><span>${esc(who(f.block))}</span><small>${esc((f.reason || '').replace(/^unassigned:\s*/, ''))}</small></div>`)
    .join('')
}

// Maintenance comes from IFACE-2 node events (battery, silence) and from stale shelters in IFACE-3.
export function maintenance(v) {
  const items = []
  const lastBy = {}
  for (const e of v.events) {
    const n = (lastBy[e.node] ||= {})
    if (e.type === 'heartbeat' && e.batt_pct != null) n.batt = e
    if (e.type === 'node_silent') n.silent = e
    if (e.type === 'node_back') n.silent = null
  }
  for (const [node, n] of Object.entries(lastBy)) {
    if (n.silent) items.push({ id: node, icon: 'silent', b: `${node} node silent`, s: `Last packet ${hmz(n.silent.last_rx_ts)} · check power and radio` })
    if (n.batt && n.batt.batt_pct < 25) {
      items.push({ id: node, icon: 'batt', lvl: n.batt.batt_pct, b: `${node} battery ${n.batt.batt_pct} %`, s: `Reported ${hmz(n.batt.rx_ts)} · swap or charge` })
    }
  }
  for (const p of v.places) {
    if (p.freshness !== 'STALE' || lastBy[p.id]?.silent) continue
    const m = v.staleMin[p.id]
    items.push({ id: p.id, icon: 'stale', b: `${p.id} feed stale${m != null ? ` · ${m} min` : ''}`, s: v.lastRx[p.id] ? `Last packet ${hmz(v.lastRx[p.id])}` : 'No packet in this event log' })
  }
  const html = items.length
    ? items.map((it) => `<button type="button" class="mt" data-sel="${esc(it.id)}" data-k="mt:${esc(it.id)}:${it.icon}">
        <i class="${it.icon}"${it.lvl != null ? ` style="--lvl:${it.lvl}%"` : ''}></i><span class="mt-t"><b>${esc(it.b)}</b><small>${esc(it.s)}</small></span><span class="go">Show</span></button>`).join('')
    : '<p class="quiet">All nodes reporting.</p>'
  return { html, count: items.length }
}

export { minutesBetween }
