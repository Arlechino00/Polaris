// Shelter node wiring (nodes/firmware/shelter_node/config.h), drawn live: each sensor box takes its line form from
// the node's last heartbeat sensor_ok mask. Solid = reporting, struck = stopped, dashed = not known yet.
// Pins and thresholds are the firmware's; supplies and passives match canary-firmware's air node (same ESP32-S3 pin map).
import { esc } from './fmt.js'

export const NODE_SENSORS = [
  { bit: 0x01, id: 'co', part: 'Winsen ZE03-CO', what: 'Carbon monoxide, ppm (electrochemical)', bus: 'UART0 · 9600', pins: 'RX 17 · TX 18', tag: 'RX17 TX18', v: '5 V supply, 3 V TTL, no level shifter',
    rule: 'Warn ≥ 30 ppm, local alarm ≥ 100 ppm. Trusted on its own when the rise is plausible. Give it 5 min after power-on.' },
  { bit: 0x02, id: 'radar', part: 'HLK-LD2410', what: 'Presence, moving or still (24 GHz radar, no camera)', bus: 'UART1 · 256000', pins: 'RX 15 · TX 16', tag: 'RX15 TX16', v: '5 V supply, 3.3 V logic',
    rule: 'Occupancy hint next to the staff tally. Never an image.' },
  { bit: 0x04, id: 'pms', part: 'Plantower PMS5003T', what: 'PM2.5 µg/m³, temperature, humidity (laser)', bus: 'UART2 · 9600', pins: 'RX 13 · TX 14', tag: 'RX13 TX14', v: '5 V supply, 3.3 V logic',
    rule: 'PM2.5 ≥ 150 µg/m³ is a smoke warning.' },
  { bit: 0x08, id: 'mq5', part: 'MQ-5 module', what: 'Combustible gas, rise over its own baseline (heated)', bus: 'ADC1 CH9', pins: 'AO → GPIO 10', tag: 'GPIO 10', v: '5 V heater (~150 mA) · AO through 15 kΩ / 10 kΩ, pin ≤ 2.5 V',
    rule: '3 min warm-up. +50 % over baseline for 5 s = gas. Alone it is a suspected fault until a second signal agrees.' },
  { bit: 0x10, id: 'ext', part: 'Household gas detector', what: 'Certified alarm, normally-closed dry contact', bus: 'GPIO · pull-up', pins: 'contact → GPIO 11', tag: 'GPIO 11', v: 'COM → GND · NC → 1 kΩ → GPIO 11 · 33 nF to GND',
    rule: 'Open contact or cut wire = alarm. Trusted on its own. Must be a dry contact: never a 9–12 V output on a 3.3 V pin.' },
]
const LOCAL = 'RGB LED 21 · 47 · 48 through 220 Ω · buzzer 39 through an NPN (10 kΩ base pull-down) · staff tally button 0'

const state = (mask, bit) => (mask == null ? 'unk' : mask & bit ? 'ok' : 'off')
const WORD = { ok: 'REPORTING', off: 'NOT REPORTING', unk: 'NOT KNOWN' }

function box(x, y, w, s, st, side) {
  const dash = st === 'unk' ? ' stroke-dasharray="5 4"' : ''
  const strike = st === 'off' ? `<path d="M${x + 6} ${y + 60} L${x + w - 6} ${y + 6}" class="sx-strike"/>` : ''
  const tx = side === 'L' ? x + 10 : x + 10
  return `<g class="sx-box s-${st}"><rect x="${x}" y="${y}" width="${w}" height="66" rx="6"${dash}/>${strike}
    <text x="${tx}" y="${y + 20}" class="sx-part">${esc(s.part)}</text>
    <text x="${tx}" y="${y + 38}" class="sx-sub">${esc(s.bus)}</text>
    <text x="${tx}" y="${y + 56}" class="sx-st">${WORD[st]}</text></g>`
}
function wire(x1, y, x2, label, below) {
  return `<path d="M${x1} ${y} H${x2}" class="sx-wire"/><circle cx="${x2}" cy="${y}" r="3" class="sx-dot"/>
    <text x="${(x1 + x2) / 2}" y="${below ? y + 15 : y - 6}" text-anchor="middle" class="sx-pin">${esc(label)}</text>`
}

// The diagram: three UART sensors on the left, analog gas, the detector contact and local outputs on the right.
export function nodeSchematic(node) {
  const mask = node?.sensors
  const L = NODE_SENSORS.slice(0, 3)
  const R = NODE_SENSORS.slice(3)
  const ys = [40, 130, 220]
  const svg = `<svg class="sx" viewBox="0 0 560 360" role="img" aria-label="Shelter node wiring: ESP32-S3 with ${NODE_SENSORS.map((s) => `${s.part} ${WORD[state(mask, s.bit)].toLowerCase()}`).join(', ')}">
    <rect x="235" y="30" width="90" height="266" rx="8" class="sx-mcu"/>
    <text x="280" y="58" text-anchor="middle" class="sx-mcu-t sx-part">ESP32-S3</text>
    <text x="280" y="76" text-anchor="middle" class="sx-mcu-t sx-sub">shelter node</text>
    <text x="280" y="246" text-anchor="middle" class="sx-mcu-t sx-sub">encrypted</text>
    <text x="280" y="264" text-anchor="middle" class="sx-mcu-t sx-sub">USB · BLE</text>
    <text x="280" y="282" text-anchor="middle" class="sx-mcu-t sx-sub">→ laptop</text>
    ${L.map((s, i) => box(10, ys[i], 160, s, state(mask, s.bit), 'L') + wire(170, ys[i] + 33, 235, s.tag)).join('')}
    ${R.map((s, i) => box(390, ys[i], 160, s, state(mask, s.bit), 'R') + wire(325, ys[i] + 33, 390, s.tag)).join('')}
    <g class="sx-box s-local"><rect x="390" y="220" width="160" height="66" rx="6"/>
      <text x="400" y="240" class="sx-part">Local warning</text><text x="400" y="258" class="sx-sub">LED 21·47·48 · buzzer 39</text>
      <text x="400" y="276" class="sx-sub">tally button 0</text></g>
    ${wire(325, 253, 390, 'GPIO')}
    <path d="M20 326 H540" class="sx-rail"/><text x="20" y="320" class="sx-pin">5 V sensor rail · its own supply, 2 A or more (node about 0.45–0.6 A, estimate)</text>
    <path d="M20 346 H540" class="sx-gnd"/><text x="20" y="342" class="sx-pin">GND (common)</text>
    ${[90, 280, 470].map((x) => `<path d="M${x} ${x === 280 ? 296 : 286} V326" class="sx-drop"/>`).join('')}
  </svg>`
  const rows = NODE_SENSORS.map((s) => {
    const st = state(mask, s.bit)
    return `<tr class="s-${st}"><th scope="row">${esc(s.part)}<small>${WORD[st]}</small></th><td>${esc(s.what)}<small>${esc(s.pins)} · ${esc(s.v)}</small></td><td>${esc(s.rule)}</td></tr>`
  }).join('')
  return `${svg}<table class="sx-t"><thead><tr><th>Sensor</th><th>Measures · wiring</th><th>Rule</th></tr></thead><tbody>${rows}</tbody></table>
    <p class="fine">${esc(LOCAL)}. Pins and thresholds from <code>nodes/firmware/shelter_node/config.h</code>; supplies and passives as in canary-firmware's air node (same pin map). No Raspberry Pi: the gateway is the laptop.</p>`
}
