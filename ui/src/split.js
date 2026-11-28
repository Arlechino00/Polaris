// Draggable divider between the chart and the rail. It sets --rail on the console grid,
// remembers the width per browser, and works with pointer and keyboard (role="separator").
const KEY = 'polaris.railWidth'
const RAIL_MIN = 340
const MAP_MIN = 480
const STEP = 24

export function initSplit(consoleEl, handle) {
  const limits = () => {
    const w = consoleEl.getBoundingClientRect().width
    return { min: RAIL_MIN, max: Math.max(RAIL_MIN, w - MAP_MIN - handle.offsetWidth) }
  }
  const current = () => document.querySelector('.rail').getBoundingClientRect().width

  function set(px, save = true) {
    const { min, max } = limits()
    const v = Math.round(Math.min(max, Math.max(min, px)))
    consoleEl.style.setProperty('--rail', `${v}px`)
    handle.setAttribute('aria-valuemin', min)
    handle.setAttribute('aria-valuemax', Math.round(max))
    handle.setAttribute('aria-valuenow', v)
    if (save) localStorage.setItem(KEY, v)
  }
  function reset() {
    consoleEl.style.removeProperty('--rail')
    localStorage.removeItem(KEY)
    handle.setAttribute('aria-valuenow', Math.round(current()))
  }

  const saved = Number(localStorage.getItem(KEY))
  if (saved) set(saved, false)
  else handle.setAttribute('aria-valuenow', Math.round(current()))

  handle.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return
    e.preventDefault() // no text selection while dragging...
    handle.focus() // ...but keep keyboard control on the divider
    handle.setPointerCapture(e.pointerId)
    document.body.classList.add('resizing')
    const right = consoleEl.getBoundingClientRect().right
    const move = (ev) => set(right - ev.clientX - handle.offsetWidth / 2)
    const up = () => {
      handle.removeEventListener('pointermove', move)
      document.body.classList.remove('resizing')
    }
    handle.addEventListener('pointermove', move)
    handle.addEventListener('pointerup', up, { once: true })
    handle.addEventListener('pointercancel', up, { once: true })
  })
  handle.addEventListener('dblclick', reset)
  handle.addEventListener('keydown', (e) => {
    const { min, max } = limits()
    const k = { ArrowLeft: current() + STEP, ArrowRight: current() - STEP, Home: max, End: min }[e.key]
    if (k == null) return
    e.preventDefault()
    set(k)
  })
  // Keep the saved width inside the limits when the window shrinks.
  window.addEventListener('resize', () => {
    if (consoleEl.style.getPropertyValue('--rail')) set(current(), false)
  })
}
