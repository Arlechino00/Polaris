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
    const fig = chart.canvas.closest('.ch')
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

// series: { id, unit, points: [{t, y, ev}], lines: [{y, label, kind}], min }
export function drawCharts(root, seriesList) {
  destroyCharts()
  for (const s of seriesList) {
    const canvas = root.querySelector(`canvas[data-series="${s.id}"]`)
    if (!canvas) continue
    const ys = s.points.map((p) => p.y).concat(s.lines.map((l) => l.y))
    const xs = s.points.map((p) => p.t)
    const datasets = [{
      data: s.points.map((p) => ({ x: p.t, y: p.y })),
      borderColor: INK,
      borderWidth: 2,
      tension: 0,
      stepped: s.stepped || false,
      // a reading the node assessed as a real event is drawn red; a sensor fault hollow
      // only on gas charts: a reading the node assessed as a real event is red, a sensor fault hollow
      pointBackgroundColor: s.points.map((p) => (s.mark && hot(p) ? STATUS.alarm : s.mark && p.ev?.assess?.label === 'sensor_fault' ? '#fff' : INK)),
      pointBorderColor: s.points.map((p) => (s.mark && hot(p) ? STATUS.alarm : INK)),
      pointBorderWidth: 1.5,
      pointRadius: 3.5,
      pointHoverRadius: 6,
      pointHitRadius: 14,
    }]
    for (const l of s.lines) {
      datasets.push({
        data: [{ x: Math.min(...xs), y: l.y }, { x: Math.max(...xs), y: l.y }],
        borderColor: STATUS[l.kind] || STATUS.info,
        borderWidth: 1.5,
        borderDash: [6, 4],
        pointRadius: 0,
        pointHitRadius: 0,
        isThreshold: true,
      })
    }
    live.push(new Chart(canvas, {
      type: 'line',
      data: { datasets },
      plugins: [thresholdLabels, crosshair],
      options: {
        animation: false,
        maintainAspectRatio: false,
        interaction: { mode: 'nearest', axis: 'x', intersect: false },
        layout: { padding: { top: 6, right: 4 } },
        scales: {
          x: {
            type: 'linear',
            min: Math.min(...xs),
            max: Math.max(...xs),
            grid: { color: GRID, drawTicks: false },
            border: { color: GRID },
            ticks: { color: INK2, font: FONT, maxTicksLimit: 4, maxRotation: 0, padding: 6, callback: (v) => hmz(new Date(v).toISOString()).split(' ')[0] },
          },
          y: {
            min: s.min ?? undefined,
            suggestedMax: Math.max(...ys) * 1.1,
            grid: { color: GRID, drawTicks: false },
            border: { display: false },
            ticks: { color: INK2, font: FONT, maxTicksLimit: 4, padding: 6 },
          },
        },
        plugins: {
          legend: { display: false },
          thresholdLabels: { lines: s.lines },
          tooltip: {
            enabled: false,
            external: external(s),
            filter: (item) => !item.dataset.isThreshold,
          },
        },
      },
    }))
  }
}
