// Shelter node configuration: pins for @gabi200's ESP32-S3 kit, thresholds, timing.
// Thresholds drive the node's LOCAL warning only (LED/buzzer for staff). The official
// shelter status (ok/degraded/unusable) is decided at the gateway/engine, with a human
// approving any evacuation. Numbers marked PLACEHOLDER are not medical guidance.
#pragma once

// ---- identity ------------------------------------------------------------
// NODE_ID, NODE_KEY_ID and NODE_KEY come from node_secrets.h, generated outside the
// repo by `nodes/gateway/provision.py --header ~/.config/cassini/node_secrets.h`.
#define SHELTER_CAPACITY 120  // SCENARIO value until real capacities are known

// ---- sensors (MCU RX / TX) -------------------------------------------------
#define PIN_CO_RX 17      // Winsen ZE03-CO, UART0, 9600
#define PIN_CO_TX 18
#define PIN_RADAR_RX 15   // HLK-LD2410 presence radar, UART1, 256000
#define PIN_RADAR_TX 16
#define PIN_PMS_RX 13     // Plantower PMS5003T (PM, temp, RH), UART2, 9600
#define PIN_PMS_TX 14
#define PIN_MQ5 10        // MQ-5 analog out, ADC1_CH9. Must be <= 3.3 V at the pin.
#define PIN_EXT_GAS 11    // household gas detector, NC dry contact to GND, pull-up
// 1 when the certified detector is wired. Unwired, the open contact reads as a permanent
// alarm (fail-safe), so set 0 for bench work without it; gas_alarm is then not reported.
#ifndef EXT_GAS_PRESENT  // EXT_GAS=0 build.sh / ota_push.py: kit without the detector wired
#define EXT_GAS_PRESENT 1
#endif

// ---- outputs and UI --------------------------------------------------------
#define PIN_LED_R 21      // RGB LED, common cathode
#define PIN_LED_G 47
#define PIN_LED_B 48
#define PIN_BUZZER 39     // active buzzer, active-high
#define PIN_BUTTON 0      // staff tally button (BOOT)
#define LED_PWM_HZ 5000
#define LED_PWM_BITS 8

// ---- sensor health bitmask (heartbeat field sensor_ok) ---------------------
#define SENSOR_CO 0x01     // ZE03 frame within SENSOR_STALE_MS
#define SENSOR_RADAR 0x02  // LD2410 frame within SENSOR_STALE_MS
#define SENSOR_PMS 0x04    // PMS5003T frame within SENSOR_STALE_MS
#define SENSOR_MQ5 0x08    // MQ-5 warmed up and reading in range
#define SENSOR_EXT 0x10    // external detector reads normal (contact closed)
#define SENSOR_STALE_MS 10000

// ---- thresholds (PLACEHOLDER: verify before the pitch) ---------------------
#define CO_WARN_PPM 30        // staff warning
#define CO_DANGER_PPM 100     // local alarm
#define PM25_SMOKE_UGM3 150   // smoke proxy -> warning
#define MQ5_WARMUP_MS 180000  // no MQ-5 verdicts before this
#define MQ5_ON_REL 50         // % rise over baseline that counts as gas
#define MQ5_OFF_REL 30        // hysteresis
#define MQ5_ON_SAMPLES 5      // consecutive 1 s samples above MQ5_ON_REL
#define MQ5_BASELINE_TAU_S 600

// ---- reporting: NODES-2 quiet profile (nodes/QUIET.md) ----------------------
// QUIET 1 (default): one frame per jittered slot, and every slot is used, so the send rate does
// not change with what happens in the shelter. Each slot carries the most useful message.
// QUIET 0: the NODES-1 behaviour (send on change, re-report an alarm every 5 s), for the stage
// demo where the alarm must reach the console within seconds:  QUIET=0 ./build.sh /dev/ttyACM0
#ifndef QUIET
#define QUIET 1
#endif
// Mean gap. A 47 B frame at LoRa SF9/125 kHz is on air 308 ms, so the EU868 1 % duty cycle
// needs a mean gap >= 30.8 s: 32 s is 0.96 %. (SF7: 92 ms, >= 9.2 s. SF10: 576 ms, >= 57.5 s.)
#define SLOT_MS 32000
#define SLOT_JITTER 0.3       // +/- 30 %: gaps of 22-42 s, no fixed beacon period
// QUIET: the first frame of a local danger goes out at once (life safety first). It is one extra
// frame and the slot schedule does not move. 0 = strict: the alarm waits for the next slot (<= 42 s);
// the local LED and buzzer react at once either way.
#define ALARM_IMMEDIATE 1
// 1: NODES-2 frames (no node id or counter on air, always 47 B). 0: version 1, readable by
// a gateway older than NODES-2.
#ifndef FRAME_V2
#define FRAME_V2 1
#endif

// QUIET 0 only:
#define HEARTBEAT_MS 30000    // must match heartbeat_s in nodes/gateway/nodes.json
#define HEARTBEAT_JITTER 0.2  // +/- 20%, so timing is not a fixed beacon
#define ENV_EVERY_MS 60000    // periodic environment report even without change
#define ENV_ALARM_EVERY_MS 5000  // BLE/USB only (exceeds EU868 LoRa 1% duty cycle): confirm local danger quickly (engine needs 2 readings)
#define ENV_MIN_GAP_MS 2000   // rate limit for change-triggered reports
#define CO_REPORT_DELTA 5     // ppm change that triggers a report
#define STATUS_COALESCE_MS 1500
#define STATUS_EVERY_MS 300000
#define SEQ_RESERVE 256       // counters reserved in NVS ahead of use
#define DIAG_EVERY_MS 5000    // '# diag' bring-up line on USB serial (0 = off); ignored by the gateway

// ---- OTA (NODES-OTA-1) ---------------------------------------------------------
// 1: Wi-Fi STA + the canary-style OTA endpoints (ota.cpp), for bench and demo builds.
// 0 (default): no Wi-Fi at all, the NODES-2 radio profile. Set by build.sh / ota_push.py.
#ifndef OTA
#define OTA 0
#endif
#define FW_VERSION "nodes-1.1.0"

// ---- radio -------------------------------------------------------------------
// Lowest power that still reaches the gateway: a smaller area where the node can be heard.
// Raise it (ESP_PWR_LVL_N0, _P3, ... _P9) if the gateway misses frames; lower (_N12) if it sits close.
#define BLE_TX_POWER ESP_PWR_LVL_N6
#define BLE_RANDOM_ADDR 1     // a new random static address at every boot: no fixed hardware address on air

// ---- BLE (shared with nodes/gateway/gateway.py) ----------------------------
#define BLE_SERVICE_UUID "6e0d0001-5a1b-4c3e-9f00-6361737331a1"
#define BLE_FRAME_CHAR_UUID "6e0d0002-5a1b-4c3e-9f00-6361737331a1"
#define BLE_MTU 185
