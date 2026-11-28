const ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }
export const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ESC[c])

const HM = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Bucharest', hour: '2-digit', minute: '2-digit', hour12: false })
export const hm = (iso) => (iso ? HM.format(new Date(iso)) : '–')

// A layer's truth label wins over a per-feature source: a SCENARIO sample never reads as LIVE HW.
const NOT_LIVE = new Set(['SCENARIO', 'REPLAY', 'SIMULATED', 'STUB'])
export const truthOf = (p) => (NOT_LIVE.has(p.label) ? p.label : p.status_source || p.label)

export const hours = (h) => (h === 0 ? '0 h' : `${+h.toFixed(1)} h`)
export const margin = (lo, hi) => (lo === hi ? hours(lo) : `${+lo.toFixed(1)}–${hours(hi)}`)

const FIELD = {
  gas_alarm: () => 'certified gas detector',
  gas: () => 'MQ gas reading high',
  smoke: () => 'smoke',
  water: () => 'water on the floor',
  co_ppm: (v) => (v ? `CO ${v} ppm` : 'CO high'),
  co2_ppm: (v) => (v ? `CO₂ ${v.toLocaleString('en-GB')} ppm` : 'CO₂ high'),
  door: (v) => `door ${v}`,
  power: (v) => `power ${v}`,
  stale_feed: () => 'feed stale',
}

// Engine status_reason -> plain words. "suspect_fault:gas" means one unconfirmed signal.
export function reasonText(reason, place) {
  if (!reason) return ''
  if (reason.startsWith('suspect_fault:')) {
    const f = reason.slice('suspect_fault:'.length)
    return `${FIELD[f] ? FIELD[f]('') : f} · one signal, not confirmed`
  }
  if (FIELD[reason]) return FIELD[reason](place?.[reason] ?? '')
  return reason.replaceAll('_', ' ')
}

// The readings in one shelter_env event that are outside normal, for the proof row.
export function readingText(ev) {
  if (!ev) return ''
  const out = []
  for (const k of ['gas_alarm', 'smoke', 'water', 'gas']) if (ev[k]) out.push(FIELD[k]())
  if (ev.co_ppm >= 35) out.push(FIELD.co_ppm(ev.co_ppm))
  if (ev.co2_ppm >= 1500) out.push(FIELD.co2_ppm(ev.co2_ppm))
  if (ev.door === 'locked') out.push('door locked')
  if (ev.power === 'lost') out.push('power lost')
  return out.join(' + ')
}
