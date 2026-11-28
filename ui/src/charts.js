// Sensor small multiples for the shelter analysis view: one measure per chart, one axis each,
// thresholds as labelled dashed lines, a crosshair tooltip, and the readings table beside them.
import { CategoryScale, Chart, Filler, LinearScale, LineController, LineElement, PointElement, Tooltip } from 'chart.js'
import { hmz } from './fmt.js'

Chart.register(LineController, LineElement, PointElement, LinearScale, CategoryScale, Tooltip, Filler)

const INK = '#12324A'
const INK2 = 'rgba(18,50,74,.72)'
const GRID = 'rgba(18,50,74,.1)'
const STATUS = { warn: '#D9A400', alarm: '#C8102E', info: 'rgba(18,50,74,.55)' }
const FONT = { family: '"Barlow Condensed", "Arial Narrow", sans-serif', size: 13, weight: 600 }

// Threshold labels at the right end of each dashed line, in text ink (never the line colour).
const thresholdLabels = {
  id: 'thresholdLabels',
  afterDatasetsDraw(c) {
    const { ctx, chartArea } = c
    ctx.save()
    ctx.font = `600 12px ${FONT.family}`
    ctx.fillStyle = INK2
    ctx.textAlign = 'left'
    for (const t of c.options.plugins.thresholdLabels?.lines || []) {
      const y = c.scales.y.getPixelForValue(t.y)
      if (y < chartArea.top || y > chartArea.bottom) continue
      ctx.fillText(t.label, chartArea.left + 4, y - 4) // left: trends usually end high on the right
    }
    ctx.restore()
  },
}
// A vertical hairline that follows the active point.
const crosshair = {
  id: 'crosshair',
  afterDraw(c) {
    const a = c.tooltip?.getActiveElements?.()
    if (!a?.length) return
    const x = a[0].element.x
    const { ctx, chartArea } = c
    ctx.save()
    ctx.strokeStyle = 'rgba(18,50,74,.35)'
    ctx.lineWidth = 1
    ctx.beginPath()
    ctx.moveTo(x, chartArea.top)
    ctx.lineTo(x, chartArea.bottom)
    ctx.stroke()
    ctx.restore()
  },
}

let live = []

// HTML tooltip above the point, so it can leave the 128px canvas instead of covering the plot.
// Text goes in with textContent: values and reasons come from node data.
function external(s) {
  return ({ chart, tooltip }) => {
    const fig = chart.canvas.closest('.ch, .cf-plot')
    let tip = fig.querySelector('.ctip')
    if (!tip) {
      tip = document.createElement('div')
      tip.className = 'ctip'
      tip.setAttribute('role', 'status')
      fig.append(tip)
    }
    if (!tooltip.opacity || !tooltip.dataPoints?.length) {
      tip.hidden = true
      return
    }
    const dp = tooltip.dataPoints[0]
    const ev = s.points[dp.dataIndex]?.ev
    const a = ev?.assess
    tip.replaceChildren()
    const line = (cls, text) => Object.assign(document.createElement('p'), { className: cls, textContent: text })
    tip.append(line('tt', hmz(new Date(dp.parsed.x).toISOString())), line('tv', `${s.title} ${dp.parsed.y}${s.unit ? ` ${s.unit}` : ''}`))
    if (a && a.label !== 'normal') {
      tip.append(line('tr', `Node reads ${a.label.replace('_', ' ')}${a.severity ? `, ${a.severity}/5` : ''}`))
      if (a.reasons?.[0]) tip.append(line('tr', a.reasons[0]))
    }
    tip.hidden = false
    const box = fig.getBoundingClientRect()
    const cv = chart.canvas.getBoundingClientRect()
    const x = cv.left - box.left + tooltip.caretX
    const w = tip.offsetWidth
    tip.style.left = `${Math.max(4, Math.min(box.width - w - 4, x - w / 2))}px`
    tip.style.top = `${cv.top - box.top + tooltip.caretY - tip.offsetHeight - 12}px`
  }
}
const hot = (p) => p.ev?.assess?.label === 'real_event' && p.ev.assess.severity >= 4

export function destroyCharts() {
  for (const c of live) c.destroy()
  live = []
}

// Threshold bands under the line in the full-screen view: a faint tint above warn and above alarm.
const bands = {
  id: 'bands',
  beforeDatasetsDraw(c) {
    const lines = c.options.plugins.bands?.lines || []
    if (!lines.length) return
    const { ctx, chartArea: ca, scales } = c
    ctx.save()
    const ls = lines.filter((l) => l.kind === 'warn' || l.kind === 'alarm').sort((p, q) => p.y - q.y)
    const py = (v) => Math.max(ca.top, Math.min(ca.bottom, scales.y.getPixelForValue(v)))
    ls.forEach((l, i) => { // each band runs from its line up to the next line (or the top), so they never overlap
      const top = i + 1 < ls.length ? py(ls[i + 1].y) : ca.top
      ctx.fillStyle = l.kind === 'alarm' ? 'rgba(200,16,46,.08)' : 'rgba(217,164,0,.10)'
      ctx.fillRect(ca.left, top, ca.right - ca.left, py(l.y) - top)
    })
    ctx.restore()
  },
}

// One chart. big: the full-screen view (more ticks, seconds on short ranges, threshold bands, an x range).
export function makeChart(canvas, s, { big = false, from, to } = {}) {
  const pts = s.points.filter((p) => (from == null || p.t >= from) && (to == null || p.t <= to))
  const ys = pts.map((p) => p.y).concat(s.lines.map((l) => l.y))
  const x0 = from ?? Math.min(...pts.map((p) => p.t))
  const x1 = to ?? Math.max(...pts.map((p) => p.t))
  const span = x1 - x0
  const tick = (v) => {
    const iso = new Date(v).toISOString()
    return span <= 15 * 60e3 ? new Date(v).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : hmz(iso).split(' ')[0]
  }
  const datasets = [{
    data: pts.map((p) => ({ x: p.t, y: p.y })),
    borderColor: INK,
    borderWidth: big ? 2.5 : 2,
    tension: 0,
    stepped: s.stepped || false,
    // only on gas charts: a reading the node assessed as a real event is red, a sensor fault hollow
    pointBackgroundColor: pts.map((p) => (s.mark && hot(p) ? STATUS.alarm : s.mark && p.ev?.assess?.label === 'sensor_fault' ? '#fff' : INK)),
    pointBorderColor: pts.map((p) => (s.mark && hot(p) ? STATUS.alarm : INK)),
    pointBorderWidth: 1.5,
    pointRadius: big ? (pts.length > 120 ? 0 : 4) : 3.5,
    pointHoverRadius: 6,
    pointHitRadius: 14,
  }]
  for (const l of s.lines) {
    datasets.push({ data: [{ x: x0, y: l.y }, { x: x1, y: l.y }], borderColor: STATUS[l.kind] || STATUS.info, borderWidth: 1.5, borderDash: [6, 4], pointRadius: 0, pointHitRadius: 0, isThreshold: true })
  }
  const font = big ? { ...FONT, size: 14 } : FONT
  return new Chart(canvas, {
    type: 'line',
    data: { datasets },
    plugins: big ? [bands, thresholdLabels, crosshair] : [thresholdLabels, crosshair],
    options: {
      animation: false,
      maintainAspectRatio: false,
      interaction: { mode: 'nearest', axis: 'x', intersect: false },
      layout: { padding: { top: 6, right: big ? 12 : 4 } },
      scales: {
        x: { type: 'linear', min: x0, max: x1, grid: { color: GRID, drawTicks: false }, border: { color: GRID },
          ticks: { color: INK2, font, maxTicksLimit: big ? 8 : 4, maxRotation: 0, padding: 6, callback: tick } },
        y: { min: s.min ?? undefined, suggestedMax: Math.max(...ys) * 1.1, grid: { color: GRID, drawTicks: false }, border: { display: false },
          ticks: { color: INK2, font, maxTicksLimit: big ? 7 : 4, padding: 6 } },
      },
      plugins: {
        legend: { display: false },
        thresholdLabels: { lines: s.lines },
        bands: { lines: s.lines },
        tooltip: { enabled: false, external: external({ ...s, points: pts }), filter: (item) => !item.dataset.isThreshold },
      },
    },
  })
}

// series: { id, unit, points: [{t, y, ev}], lines: [{y, label, kind}], min }
export function drawCharts(root, seriesList) {
  destroyCharts()
  for (const s of seriesList) {
    const canvas = root.querySelector(`canvas[data-series="${s.id}"]`)
    if (canvas) live.push(makeChart(canvas, s))
  }
}
