// One sensor chart, full screen: a time range (1 min to 24 h, or all), the chart with its warn and alarm bands,
// and what the officer needs from it: latest, min, max, mean, how long it sat over each line, when it first
// crossed the alarm line, and how fast it is moving. Ranges count back from the newest reading, so a replay or
// a sample log reads the same way as live data.
import { makeChart } from './charts.js'
import { esc, hmz } from './fmt.js'

const RANGES = [['1m', 'Last 1 min', 60e3], ['10m', '10 min', 600e3], ['1h', '1 h', 3600e3], ['6h', '6 h', 21600e3], ['24h', '24 h', 86400e3], ['all', 'All', Infinity]]
const CLOSE = '<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/></svg>'
let chart = null

const dur = (ms) => (ms < 60e3 ? `${Math.round(ms / 1000)} s` : ms < 3600e3 ? `${Math.floor(ms / 60e3)} min ${Math.round((ms % 60e3) / 1000)} s` : `${Math.floor(ms / 3600e3)} h ${Math.round((ms % 3600e3) / 60e3)} min`)
const num = (x) => (Number.isInteger(x) ? String(x) : x.toFixed(1))

// The level of a series from its newest reading: alarm over an alarm line, warn over a warn line.
export function levelOf(s) {
  const y = s.points[s.points.length - 1]?.y
  if (y == null) return null
  if (s.lines.some((l) => l.kind === 'alarm' && y >= l.y)) return 'crit'
  if (s.lines.some((l) => l.kind === 'warn' && y >= l.y)) return 'warn'
  return null
}

function stats(s, pts) {
  const ys = pts.map((p) => p.y)
  const last = pts[pts.length - 1]
  const over = (lim) => { // time spent at or over a line, holding each reading until the next one
    let ms = 0
    for (let i = 0; i < pts.length - 1; i++) if (pts[i].y >= lim) ms += pts[i + 1].t - pts[i].t
    return ms
  }
  const warn = s.lines.find((l) => l.kind === 'warn')
  const alarm = s.lines.find((l) => l.kind === 'alarm')
  const firstAlarm = alarm ? pts.find((p) => p.y >= alarm.y) : null
  const prev = pts.length > 1 ? pts[pts.length - 2] : null
  const rate = prev && last.t > prev.t ? ((last.y - prev.y) / (last.t - prev.t)) * 60e3 : null
  const unit = s.unit ? ` ${s.unit}` : ''
  const rows = [
    ['Latest', `${num(last.y)}${unit}`, hmz(new Date(last.t).toISOString())],
    ['Min', `${num(Math.min(...ys))}${unit}`, ''],
    ['Max', `${num(Math.max(...ys))}${unit}`, hmz(new Date(pts[ys.indexOf(Math.max(...ys))].t).toISOString())],
    ['Mean', `${num(ys.reduce((a, b) => a + b, 0) / ys.length)}${unit}`, `${pts.length} readings`],
  ]
  if (rate != null) rows.push(['Trend', `${rate > 0 ? '+' : ''}${num(rate)}${unit} / min`, rate > 0 ? 'rising' : rate < 0 ? 'falling' : 'steady'])
  const still = (l) => (last.y >= l.y ? 'still over' : '')
  // the newest reading has no next one to hold until, so a fresh crossing reads "just crossed", not "0 s"
  const held = (l) => { const ms = over(l.y); return ms === 0 && last.y >= l.y ? 'just crossed' : dur(ms) }
  if (warn) rows.push([`Over ${warn.label}`, held(warn), still(warn)])
  if (alarm) rows.push([`Over ${alarm.label}`, held(alarm), firstAlarm ? `first at ${hmz(new Date(firstAlarm.t).toISOString())}${still(alarm) ? ' · still over' : ''}` : 'never'])
  return rows
}

export function openChartFull(s, { place } = {}) {
  closeChartFull()
  const span = s.points[s.points.length - 1].t - s.points[0].t
  let range = span <= 3600e3 ? 'all' : '1h'
  const dlg = document.createElement('dialog')
  dlg.className = 'cfull'
  dlg.setAttribute('aria-label', `${s.title} full screen`)
  document.body.append(dlg)

  function paint() {
    const [, , ms] = RANGES.find((r) => r[0] === range)
    const end = s.points[s.points.length - 1].t
    const from = ms === Infinity ? s.points[0].t : end - ms
    const pts = s.points.filter((p) => p.t >= from)
    const lvl = levelOf(s)
    dlg.classList.toggle('crit', lvl === 'crit')
    dlg.classList.toggle('warn', lvl === 'warn')
    const word = lvl === 'crit' ? '<span class="cf-lvl crit">ALARM</span>' : lvl === 'warn' ? '<span class="cf-lvl warn">WARN</span>' : ''
    dlg.innerHTML = `<div class="cf-head"><div><h2>${esc(place ? `${place} · ` : '')}${esc(s.title)}</h2><p>${esc(s.src || '')}${s.unit ? ` · ${esc(s.unit)}` : ''}</p></div>${word}
        <button type="button" class="cf-close" aria-label="Close">${CLOSE}</button></div>
      <div class="cf-ranges" role="group" aria-label="Time range">${RANGES.map(([k, t]) => `<button type="button" data-r="${k}" aria-pressed="${k === range}">${t}</button>`).join('')}</div>
      ${pts.length >= 2 ? `<div class="cf-plot"><canvas aria-label="${esc(s.title)}, ${pts.length} readings"></canvas></div>` : `<p class="cf-none">Fewer than two readings in this range. The newest is ${hmz(new Date(end).toISOString())}.</p>`}
      ${pts.length ? `<dl class="cf-stats">${stats(s, pts).map(([k, v, sub]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}${sub ? `<small>${esc(sub)}</small>` : ''}</dd></div>`).join('')}</dl>
      <details class="cf-tbl"><summary>Readings in range <span>${pts.length}</span></summary><table><thead><tr><th>Time</th><th>${esc(s.title)}</th><th>Node reads</th></tr></thead><tbody>
        ${[...pts].reverse().slice(0, 500).map((p) => `<tr><td>${hmz(new Date(p.t).toISOString())}</td><td>${esc(num(p.y))}</td><td>${esc(p.ev?.assess && p.ev.assess.label !== 'normal' ? `${p.ev.assess.label.replace('_', ' ')}${p.ev.assess.severity ? ` ${p.ev.assess.severity}/5` : ''}` : '–')}</td></tr>`).join('')}</tbody></table></details>` : ''}`
    chart?.destroy()
    chart = null
    const cv = dlg.querySelector('canvas')
    if (cv) chart = makeChart(cv, s, { big: true, from, to: end })
  }

  dlg.addEventListener('click', (e) => {
    const r = e.target.closest('[data-r]')
    if (r) { range = r.dataset.r; paint(); dlg.querySelector(`[data-r="${range}"]`)?.focus(); return }
    if (e.target.closest('.cf-close') || e.target === dlg) closeChartFull() // the backdrop closes it too
  })
  dlg.addEventListener('close', () => closeChartFull())
  paint()
  dlg.showModal()
  dlg.querySelector(`[data-r="${range}"]`)?.focus()
}

export function closeChartFull() {
  const dlg = document.querySelector('dialog.cfull')
  chart?.destroy()
  chart = null
  if (!dlg) return
  if (dlg.open) dlg.close()
  dlg.remove()
}
