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
#define EXT_GAS_PRESENT 1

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

// ---- reporting -------------------------------------------------------------
// Quiet by default: frames go out on change, plus a slow, jittered heartbeat.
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

// ---- BLE (shared with nodes/gateway/gateway.py) ----------------------------
#define BLE_SERVICE_UUID "6e0d0001-5a1b-4c3e-9f00-6361737331a1"
#define BLE_FRAME_CHAR_UUID "6e0d0002-5a1b-4c3e-9f00-6361737331a1"
#define BLE_MTU 185
