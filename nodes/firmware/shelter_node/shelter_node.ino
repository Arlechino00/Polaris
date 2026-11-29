// NODES-1 shelter node for the ESP32-S3 sensor kit.
//
// Reads CO (ZE03), presence (LD2410), PM/temp/RH (PMS5003T), combustible gas (MQ-5)
// and a certified household gas detector, keeps a staff occupancy tally, warns staff
// locally (LED + buzzer, no network needed), and sends encrypted frames
// (nodes/gateway/frame.py format) over BLE notify and as "F1:<hex>" lines on USB.
//
// Board: ESP32-S3, USB CDC on boot (Serial = USB). See README.md for build/flash.

#include <Arduino.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <Preferences.h>

#include "config.h"
#include "src/counter.h"
#include "src/frame.h"
#include "src/sensors.h"
#include "ota.h"
#if OTA
static void local_safety();
#endif

#if __has_include("node_secrets.h")
#include "node_secrets.h"
#else
#error "node_secrets.h missing: run nodes/gateway/provision.py --header ~/.config/cassini/node_secrets.h and build with nodes/firmware/build.sh"
#endif

// ---------------------------------------------------------------- state
struct Readings {
  bool co_ok = false;
  uint16_t co_ppm = 0;
  uint32_t co_ms = 0;

  bool radar_ok = false;
  uint8_t presence = 0;  // 0 none, 1 moving, 2 still, 3 moving+still
  uint32_t radar_ms = 0;

  bool pms_ok = false;
  uint16_t pm25 = 0;
  int16_t temp_x10 = 0;
  uint8_t rh = 0;
  uint32_t pms_ms = 0;

  bool mq_warm = false;
  float mq_base_mv = 0;
  uint8_t gas_rel = 0;
  bool gas = false;
  uint8_t gas_streak = 0;

  bool gas_alarm = false;  // certified detector: contact open (alarm or wire cut)
} r;

enum Local { LOCAL_WARMUP, LOCAL_OK, LOCAL_WARN, LOCAL_DANGER };

static Preferences prefs;
static int space_left = SHELTER_CAPACITY;
static bool full_override = false;
static bool status_dirty = true;
static uint32_t status_changed_ms = 0, last_status_ms = 0;
static uint32_t last_env_ms = 0, next_heartbeat_ms = 0;
static uint16_t last_sent_co = 0;
static uint8_t last_sent_presence = 255;
static bool last_sent_gas = false, last_sent_alarm = false;
static Local last_sent_local = LOCAL_WARMUP;
static uint32_t boot_ms = 0;

static BLECharacteristic *frame_char = nullptr;
static volatile bool ble_connected = false;

// ---------------------------------------------------------------- counter
// Reserve SEQ_RESERVE counters in NVS before using any of them, so a reboot can never
// reuse a seq (and therefore never reuse a nonce) under the same key. The namespace is
// per key_id: a re-provisioned key starts a fresh counter space.
//
// Any NVS failure latches a fault (src/counter.c) and the node stops transmitting for
// good rather than risk a reused nonce. The local staff alarm keeps working.
static counter_t ctr;

static bool nvs_open(void *) {
  char ns[12];
  snprintf(ns, sizeof ns, "seq_k%u", (unsigned)NODE_KEY_ID);
  return prefs.begin(ns, false);
}
static bool nvs_get(void *, uint32_t *out) {
  if (!prefs.isKey("hi")) return false;
  *out = prefs.getUInt("hi", 0);
  return true;
}
static size_t nvs_put(void *, uint32_t v) { return prefs.putUInt("hi", v); }

static void seq_init() {
  counter_init(&ctr, counter_store_t{nullptr, nvs_open, nvs_get, nvs_put}, SEQ_RESERVE);
  if (ctr.fault) Serial.printf("# FAULT: %s; transmission stopped\n", ctr.why);
}

// Returns false if no fresh counter can be guaranteed; the caller must not send.
static bool seq_next(uint32_t *out) {
  bool was = ctr.fault;
  bool ok = counter_next(&ctr, out);
  if (!was && ctr.fault) Serial.printf("# FAULT: %s; transmission stopped\n", ctr.why);
  return ok;
}

// ---------------------------------------------------------------- output
class ServerCb : public BLEServerCallbacks {
  void onConnect(BLEServer *) override { ble_connected = true; }
  void onDisconnect(BLEServer *s) override {
    ble_connected = false;
    s->startAdvertising();
  }
};

static void ble_init() {
  BLEDevice::init("");  // no device name: nothing on air names the node (it was "N-<id>")
#if BLE_RANDOM_ADDR
  // Random static address, new at each boot (two top bits 11; NimBLE takes it little-endian).
  // The gateway finds nodes by service UUID and tells them apart by their frames, not by address.
  uint8_t addr[6];
  esp_fill_random(addr, sizeof addr);
  addr[5] |= 0xC0;
  if (!(BLEDevice::setOwnAddr(addr) && BLEDevice::setOwnAddrType(BLE_OWN_ADDR_RANDOM)))
    Serial.println("# BLE random address refused; using the public address");
#endif
  BLEDevice::setPower(BLE_TX_POWER, ESP_BLE_PWR_TYPE_DEFAULT);
  BLEDevice::setPower(BLE_TX_POWER, ESP_BLE_PWR_TYPE_ADV);
  BLEDevice::setMTU(BLE_MTU);  // frames are up to 51 B; the default MTU would cut them to 20
  BLEServer *server = BLEDevice::createServer();
  server->setCallbacks(new ServerCb());
  BLEService *svc = server->createService(BLE_SERVICE_UUID);
  frame_char = svc->createCharacteristic(BLE_FRAME_CHAR_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  // NimBLE adds the CCCD (0x2902) itself for NOTIFY characteristics.
  svc->start();
  BLEAdvertising *adv = BLEDevice::getAdvertising();
  adv->addServiceUUID(BLE_SERVICE_UUID);
  adv->start();
}

static void led(uint8_t rr, uint8_t gg, uint8_t bb) {
  ledcWrite(PIN_LED_R, rr);
  ledcWrite(PIN_LED_G, gg);
  ledcWrite(PIN_LED_B, bb);
}

static void send(const payload_t &p) {
  uint32_t s;
  if (!seq_next(&s)) return;  // counter fault: never transmit with an unreserved seq
  uint8_t out[FRAME_MAX];
#if FRAME_V2
  size_t n = frame_seal_v2(out, NODE_KEY, NODE_ID, NODE_KEY_ID, s, &p);  // NODES-2: no id on air, always 47 B
#else
  size_t n = frame_seal(out, NODE_KEY, NODE_ID, NODE_KEY_ID, s, &p);
#endif
  if (n == 0) {
    Serial.println("# frame overflow, not sent");
    return;
  }
  char line[3 + 2 * FRAME_MAX + 1];
  memcpy(line, "F1:", 3);
  for (size_t i = 0; i < n; i++) sprintf(line + 3 + 2 * i, "%02x", out[i]);
  Serial.println(line);  // USB fallback: gateway.py --link serial
#if OTA
  if (ota_ble_stopped()) return;  // BLE is down for an upload; the node reboots right after
#endif
  if (ble_connected && frame_char) {
    frame_char->setValue(out, n);
    frame_char->notify();
  }
}

// ---------------------------------------------------------------- sensors
// Raw byte counters per UART, printed in the "# diag" line (bring-up aid; '#' lines are
// ignored by the gateway).
static uint32_t rx_co = 0, rx_radar = 0, rx_pms = 0;
// Winsen ZE03 active upload: FF gas unit decimals hi lo rangeHi rangeLo checksum,
// checksum = (~sum(bytes 1..7)) + 1. Decimal handling: verify against the module.
static void poll_co() {
  static uint8_t b[9];
  static uint8_t n = 0;
  while (Serial0.available()) {
    uint8_t c = Serial0.read();
    rx_co++;
    if (n == 0 && c != 0xFF) continue;
    if (n == 1 && c != 0x86) {  // not a ZE03 gas frame: resync, keeping a new start byte
      n = c == 0xFF ? 1 : 0;
      continue;
    }
    b[n++] = c;
    if (n < 9) continue;
    n = 0;
    uint16_t ppm;
    if (!ze03_parse(b, &ppm)) continue;  // src/sensors.h: FF 86 conc_hi conc_lo gas_id decimals ...
    r.co_ppm = ppm;
    r.co_ok = true;
    r.co_ms = millis();
  }
}

// HLK-LD2410 reporting frame: F4 F3 F2 F1 | len(LE16) | 02|01, AA, state, ... | F8 F7 F6 F5
static void poll_radar() {
  static uint8_t b[64];
  static uint8_t n = 0;
  static const uint8_t head[4] = {0xF4, 0xF3, 0xF2, 0xF1};
  while (Serial1.available()) {
    uint8_t c = Serial1.read();
    rx_radar++;
    if (n < 4) {
      if (c == head[n]) b[n++] = c;
      else n = (c == head[0]) ? 1 : 0;
      continue;
    }
    b[n++] = c;
    if (n == 6 && (b[4] | b[5] << 8) > (int)sizeof b - 10) n = 0;  // implausible length
    if (n < 6) continue;
    uint16_t len = b[4] | b[5] << 8;
    if (n < 6 + len + 4) continue;
    const uint8_t *d = b + 6;
    const uint8_t *tail = b + 6 + len;
    if (tail[0] == 0xF8 && tail[1] == 0xF7 && tail[2] == 0xF6 && tail[3] == 0xF5 && len >= 3 &&
        (d[0] == 0x01 || d[0] == 0x02) && d[1] == 0xAA && d[2] <= 3) {
      r.presence = d[2];
      r.radar_ok = true;
      r.radar_ms = millis();
    }
    n = 0;
  }
}

// PMS5003T: 42 4D | len(BE16)=28 | 13 x BE16 data | BE16 checksum (sum of preceding bytes).
// data[4] = PM2.5 atmospheric, data[9] = temperature x10 (signed), data[10] = RH x10.
static void poll_pms() {
  static uint8_t b[32];
  static uint8_t n = 0;
  while (Serial2.available()) {
    uint8_t c = Serial2.read();
    rx_pms++;
    if (n == 0 && c != 0x42) continue;
    if (n == 1 && c != 0x4D) {
      n = 0;
      continue;
    }
    b[n++] = c;
    if (n < 32) continue;
    n = 0;
    uint16_t pm25, rh10;
    int16_t t10;
    if (!pms5003t_parse(b, &pm25, &t10, &rh10)) continue;  // src/sensors.h: PM2.5 word 4, T word 10, RH word 11
    r.pm25 = pm25;
    r.temp_x10 = t10;
    r.rh = rh10 / 10 > 100 ? 100 : rh10 / 10;
    r.pms_ok = true;
    r.pms_ms = millis();
  }
}

// MQ-5: relative rise over a slow rolling baseline. It says "gas detected", never ppm.
static void sample_mq5() {
  static uint32_t last = 0;
  uint32_t now = millis();
  if (now - last < 1000) return;
  last = now;
  float mv = analogReadMilliVolts(PIN_MQ5);
  if (now - boot_ms < MQ5_WARMUP_MS) {
    r.mq_base_mv = r.mq_base_mv == 0 ? mv : r.mq_base_mv + (mv - r.mq_base_mv) * 0.05f;
    return;
  }
  r.mq_warm = true;
  float base = r.mq_base_mv > 50 ? r.mq_base_mv : 50;
  float rel = (mv - base) / base * 100.0f;
  r.gas_rel = rel <= 0 ? 0 : (rel >= 255 ? 255 : (uint8_t)rel);
  if (r.gas_rel >= MQ5_ON_REL) {
    if (r.gas_streak < 255) r.gas_streak++;
    if (r.gas_streak >= MQ5_ON_SAMPLES) r.gas = true;
  } else {
    r.gas_streak = 0;
    if (r.gas_rel < MQ5_OFF_REL) r.gas = false;
  }
  if (!r.gas) r.mq_base_mv += (mv - r.mq_base_mv) / MQ5_BASELINE_TAU_S;  // track drift, not leaks
}

// NC contact to GND with pull-up: LOW = normal. HIGH = alarm, or the wire is cut. Both fail safe.
static void sample_ext_gas() {
  if (!EXT_GAS_PRESENT) return;
  static uint32_t since = 0;
  static bool raw_last = false;
  bool raw = digitalRead(PIN_EXT_GAS) == HIGH;
  if (raw != raw_last) {
    raw_last = raw;
    since = millis();
  } else if (millis() - since > 200) {
    r.gas_alarm = raw;
  }
}

static uint8_t sensor_mask() {
  uint32_t now = millis();
  uint8_t m = 0;
  if (r.co_ok && now - r.co_ms < SENSOR_STALE_MS) m |= SENSOR_CO;
  if (r.radar_ok && now - r.radar_ms < SENSOR_STALE_MS) m |= SENSOR_RADAR;
  if (r.pms_ok && now - r.pms_ms < SENSOR_STALE_MS) m |= SENSOR_PMS;
  if (r.mq_warm) m |= SENSOR_MQ5;
  if (EXT_GAS_PRESENT && !r.gas_alarm) m |= SENSOR_EXT;
  return m;
}

// ---------------------------------------------------------------- staff tally
// short press: one person in (space -1) | 1-3 s: one out (+1) | >= 5 s: toggle FULL
static void poll_button() {
  static bool down = false;
  static uint32_t t0 = 0;
  bool pressed = digitalRead(PIN_BUTTON) == LOW;
  uint32_t now = millis();
  if (pressed && !down) {
    down = true;
    t0 = now;
  } else if (!pressed && down) {
    down = false;
    uint32_t held = now - t0;
    if (held < 30) return;  // bounce
    if (held >= 5000) full_override = !full_override;
    else if (held >= 1000) space_left = space_left < SHELTER_CAPACITY ? space_left + 1 : SHELTER_CAPACITY;
    else space_left = space_left > 0 ? space_left - 1 : 0;
    status_dirty = true;
    status_changed_ms = now;
    digitalWrite(PIN_BUZZER, HIGH);  // click so staff know it registered
    delay(20);
    digitalWrite(PIN_BUZZER, LOW);
  }
}

// ---------------------------------------------------------------- local warning
static Local local_state() {
  bool co_live = sensor_mask() & SENSOR_CO;
  if (r.gas_alarm) return LOCAL_DANGER;  // certified detector: trust it on its own
  if (co_live && r.co_ppm >= CO_DANGER_PPM) return LOCAL_DANGER;
  if (r.gas && co_live && r.co_ppm >= CO_WARN_PPM) return LOCAL_DANGER;  // two signals agree
  if (millis() - boot_ms < MQ5_WARMUP_MS) return LOCAL_WARMUP;
  if (r.gas) return LOCAL_WARN;  // MQ-5 alone: suspect until a second signal
  if (co_live && r.co_ppm >= CO_WARN_PPM) return LOCAL_WARN;
  if ((sensor_mask() & SENSOR_PMS) && r.pm25 >= PM25_SMOKE_UGM3) return LOCAL_WARN;
  if ((sensor_mask() & (SENSOR_CO | SENSOR_PMS)) != (SENSOR_CO | SENSOR_PMS)) return LOCAL_WARN;
  return LOCAL_OK;
}

static void show(Local s) {
  uint32_t now = millis();
  if (ctr.fault && s != LOCAL_DANGER) {
    // Radio off for nonce safety: fast blue blink. Danger still wins, so staff keep the alarm.
    led(0, 0, ((now / 150) % 2) ? 255 : 0);
    digitalWrite(PIN_BUZZER, LOW);
    return;
  }
  switch (s) {
    case LOCAL_WARMUP: led(40 + 30 * ((now / 500) % 2), 0, 60); break;  // purple pulse
    case LOCAL_OK: led(0, 60, 0); break;
    case LOCAL_WARN: led(180, 90, 0); break;
    case LOCAL_DANGER: led(((now / 250) % 2) ? 255 : 0, 0, 0); break;
  }
  bool beep = s == LOCAL_DANGER && (now % 1000) < 200;
  digitalWrite(PIN_BUZZER, beep ? HIGH : LOW);
}

// ---------------------------------------------------------------- reports
static void send_env(Local s) {
  uint8_t m = sensor_mask();
  payload_t p;
  payload_begin(&p, MSG_SHELTER_ENV);
  if (m & SENSOR_CO) payload_u16(&p, F_CO_PPM, r.co_ppm);  // missing = not sensed
  if (r.mq_warm) {
    payload_u8(&p, F_GAS, r.gas);
    payload_u8(&p, F_GAS_REL, r.gas_rel);
  }
  if (EXT_GAS_PRESENT) payload_u8(&p, F_GAS_ALARM, r.gas_alarm);
  if (m & SENSOR_PMS) {
    payload_u16(&p, F_PM25, r.pm25);
    payload_i16(&p, F_TEMP_C, r.temp_x10);
    payload_u8(&p, F_RH, r.rh);
  }
  if (m & SENSOR_RADAR) payload_u8(&p, F_PRESENCE, r.presence);
  send(p);
  last_env_ms = millis();
  last_sent_co = r.co_ppm;
  last_sent_presence = r.presence;
  last_sent_gas = r.gas;
  last_sent_alarm = r.gas_alarm;
  last_sent_local = s;
}

static void send_status() {
  payload_t p;
  payload_begin(&p, MSG_SHELTER_STATUS);
  payload_u16(&p, F_SPACE_LEFT, full_override ? 0 : space_left);  // absolute, never deltas
  payload_u16(&p, F_CAPACITY, SHELTER_CAPACITY);
  send(p);
  status_dirty = false;
  last_status_ms = millis();
}

static void send_heartbeat() {
  payload_t p;
  payload_begin(&p, MSG_HEARTBEAT);
  payload_u32(&p, F_UPTIME_S, millis() / 1000);
  payload_u8(&p, F_RESET_REASON, (uint8_t)esp_reset_reason());
  payload_u8(&p, F_SENSOR_OK, sensor_mask());
  send(p);
  float jitter = 1.0f + HEARTBEAT_JITTER * ((float)(esp_random() % 2001) / 1000.0f - 1.0f);
  next_heartbeat_ms = millis() + (uint32_t)(HEARTBEAT_MS * jitter);
}

#if QUIET
// ---------------------------------------------------------------- NODES-2 slots
// One frame per slot at a jittered, steady rate. What it carries depends on the moment; how
// often frames go out does not. An observer sees the same 47 B random-looking frames whether
// the shelter is calm, filling up or in alarm.
static uint32_t next_slot_ms;
static uint8_t slot_turn;

static void schedule_slot() {
  float j = 1.0f + SLOT_JITTER * ((float)(esp_random() % 2001) / 1000.0f - 1.0f);
  next_slot_ms = millis() + (uint32_t)(SLOT_MS * j);
}

static void send_slot(Local s, bool env_changed) {
  if (s == LOCAL_DANGER || env_changed) send_env(s);
  else if (status_dirty) send_status();
  else switch (slot_turn++ % 3) {  // nothing new: rotate, so the gateway still sees each kind regularly
      case 0: send_env(s); break;
      case 1: send_status(); break;
      default: send_heartbeat(); break;
    }
  schedule_slot();
}
#endif

// ---------------------------------------------------------------- main
void setup() {
  boot_ms = millis();
  Serial.begin(115200);
  Serial0.begin(9600, SERIAL_8N1, PIN_CO_RX, PIN_CO_TX);
  Serial1.begin(256000, SERIAL_8N1, PIN_RADAR_RX, PIN_RADAR_TX);
  Serial2.begin(9600, SERIAL_8N1, PIN_PMS_RX, PIN_PMS_TX);
  pinMode(PIN_EXT_GAS, INPUT_PULLUP);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_BUZZER, LOW);
  analogSetPinAttenuation(PIN_MQ5, ADC_11db);
  ledcAttach(PIN_LED_R, LED_PWM_HZ, LED_PWM_BITS);
  ledcAttach(PIN_LED_G, LED_PWM_HZ, LED_PWM_BITS);
  ledcAttach(PIN_LED_B, LED_PWM_HZ, LED_PWM_BITS);
  seq_init();
  ble_init();
  Serial.printf("# shelter node %u key %u seq %lu ready, %s\n", (unsigned)NODE_ID, (unsigned)NODE_KEY_ID,
                (unsigned long)ctr.seq, QUIET ? "quiet slots" : "send on change");
#if OTA
  ota_begin(local_safety);
#endif
#if QUIET
  next_slot_ms = millis() + esp_random() % SLOT_MS;  // no frame at power-on: the first slot is random
#else
  send_heartbeat();
#endif
}

#if DIAG_EVERY_MS > 0
static void diag() {
  static uint32_t last = 0;
  if (millis() - last < DIAG_EVERY_MS) return;
  last = millis();
  Serial.printf("# diag up=%lus rx co=%lu radar=%lu pms=%lu | ok=0x%02x co=%u pres=%u pm25=%u t=%.1f rh=%u | "
                "mq5=%lumV base=%.0f rel=%u gas=%d | ext_pin=%d alarm=%d | fault=%d\n",
                (unsigned long)(millis() / 1000), (unsigned long)rx_co, (unsigned long)rx_radar, (unsigned long)rx_pms,
                sensor_mask(), r.co_ppm, r.presence, r.pm25, r.temp_x10 / 10.0, r.rh,
                (unsigned long)analogReadMilliVolts(PIN_MQ5), r.mq_base_mv, r.gas_rel, r.gas,
                digitalRead(PIN_EXT_GAS), r.gas_alarm, ctr.fault);
}
#endif

#if OTA
// The local warning alone (no frames): run for every chunk of an OTA upload, which blocks loop().
static void local_safety() {
  poll_co();
  poll_pms();
  sample_mq5();
  sample_ext_gas();
  show(local_state());
}
#endif

void loop() {
#if OTA
  ota_loop();
#endif
  poll_co();
  poll_radar();
  poll_pms();
  sample_mq5();
  sample_ext_gas();
  poll_button();
#if DIAG_EVERY_MS > 0
  diag();
#endif

  uint32_t now = millis();
  Local s = local_state();
  show(s);

  bool changed = s != last_sent_local || r.gas != last_sent_gas || r.gas_alarm != last_sent_alarm ||
                 r.presence != last_sent_presence ||
                 abs((int)r.co_ppm - (int)last_sent_co) >= CO_REPORT_DELTA;
#if QUIET
  // A new local danger goes out at once (once per episode: send_env records it as sent).
  if (ALARM_IMMEDIATE && s == LOCAL_DANGER && last_sent_local != LOCAL_DANGER) send_env(s);
  if ((int32_t)(now - next_slot_ms) >= 0) send_slot(s, changed);
#else
  // In danger, report every ENV_ALARM_EVERY_MS so the alarm is confirmed (or cleared) within seconds.
  uint32_t env_every = s == LOCAL_DANGER ? ENV_ALARM_EVERY_MS : ENV_EVERY_MS;
  if ((changed && now - last_env_ms >= ENV_MIN_GAP_MS) || now - last_env_ms >= env_every) send_env(s);
  if ((status_dirty && now - status_changed_ms >= STATUS_COALESCE_MS) || now - last_status_ms >= STATUS_EVERY_MS)
    send_status();
  if ((int32_t)(now - next_heartbeat_ms) >= 0) send_heartbeat();
#endif
  delay(5);
}
