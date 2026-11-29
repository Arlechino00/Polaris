# Polaris shelter node firmware (NODES-1, ESP32-S3 kit)

Monitors the inside of a shelter, warns staff on the spot, and reports encrypted frames to the gateway (`nodes/gateway/`).

| Sensor | Field(s) sent | Notes |
|---|---|---|
| Winsen ZE03-CO (UART0, GPIO17/18, 9600) | `co_ppm` | Electrochemical, real ppm |
| HLK-LD2410 radar (UART1, GPIO15/16, 256000) | `presence` | No camera, no microphone |
| Plantower PMS5003T (UART2, GPIO13/14, 9600) | `pm25`, `temp_c`, `rh` | PM2.5 doubles as a smoke proxy |
| MQ-5 (GPIO10, ADC1_CH9) | `gas`, `gas_rel` | Rise over a rolling baseline. **Never ppm.** Warm-up is 3 min |
| Household gas detector, NC contact (GPIO11) | `gas_alarm` | Certified, independent second signal. An open contact or a cut wire both mean alarm |
| Button (GPIO0) | `space_left` | Staff tally |

Outputs: RGB LED (GPIO21/47/48), buzzer (GPIO39). The optional OLED isn't used yet.

## Behaviour

**Local warning** (works without any network):

| State | Shown as | Triggered by |
|---|---|---|
| Warming up | purple pulse | the first 3 min after boot |
| OK | green | nothing below |
| Warning | amber | MQ-5 alone, CO ≥ 30 ppm, PM2.5 ≥ 150, or the CO or PMS sensor gone silent |
| Danger | red flash + beep | the certified detector, CO ≥ 100 ppm, or MQ-5 **and** CO ≥ 30 ppm |
| Radio stopped | fast blue blink | a counter fault (below). Danger still shows over it, so staff keep the alarm |

- One cheap signal only warns. Danger needs the certified detector or two signals that agree.
- **Thresholds are placeholders, not medical guidance.** The official `ok`/`degraded`/`unusable` status is decided at the gateway or engine, and a human approves any evacuation.

**Staff tally:**
- short press: one person in (space −1)
- hold 1–3 s: one out (+1)
- hold ≥ 5 s: toggle FULL

`space_left` is always sent as an absolute number.

**Reporting (NODES-2 quiet profile, the default; see [../QUIET.md](../QUIET.md)):**
- **One frame per slot,** every 22–42 s (32 s ± 30 %). Every slot is used, so the rate doesn't reveal what happens in the shelter.
- **A slot carries** `shelter_env` if something changed or the shelter is in danger, else a pending `shelter_status`, else a rotation of environment, status and `heartbeat` (`uptime_s`, `reset_reason`, `sensor_ok`).
- **The first frame of a local danger goes out at once** (`ALARM_IMMEDIATE`).
- **Frames are version 2:** 47 B each, with no node ID or counter on air.
- **Bluetooth:** no device name, a random address at each boot, −6 dBm.

**Stage-demo profile (`QUIET=0 ./build.sh …`), the NODES-1 behaviour:**
- `shelter_env` on change (CO ±5 ppm, gas, alarm, presence, local state), at most every 2 s, every 5 s while in danger, and otherwise every 60 s.
- `shelter_status` 1.5 s after a tally change, and every 5 min.
- `heartbeat` every 30 s ± 20 %.

`sensor_ok` bitmask:

| Bit | Value | Meaning |
|---|---|---|
| CO | 0x01 | ZE03 frame in the last 10 s |
| RADAR | 0x02 | LD2410 frame in the last 10 s |
| PMS | 0x04 | PMS5003T frame in the last 10 s |
| MQ5 | 0x08 | MQ-5 warmed up |
| EXT | 0x10 | external detector contact closed (normal) |

**Every frame goes out on two links:**
- as a BLE notification (service `6e0d0001-…`, MTU 185);
- as a `F1:<hex>` line on USB serial.

Run the gateway on one link at a time. If both feed it, the second copy is rejected as a replay.

**Crypto and nonce safety:**
- ChaCha20-Poly1305 (Monocypher 4.0.2, unmodified, BSD-2/CC0), with the nonce derived from the node ID, key ID and counter. Pseudonyms use Monocypher's keyed BLAKE2b.
- The frame counter (`src/counter.c`) is reserved 256 ahead in NVS under a namespace per key ID, so a reboot never reuses a nonce.
- **Any NVS failure latches a counter fault, and the node never transmits again until it's reflashed with a new key ID.** That covers NVS not opening, a reservation not saving, a read-back mismatch, or the counter space running out. It never falls back to counter 0.
- **`build.sh` flashes each (node ID, key ID) once.** Successful uploads are recorded in `~/.config/cassini/flashed.txt`, and a repeat is refused with the provision command for the next key ID. A second board with the same secrets, or a reflash after `erase_flash`, would otherwise restart the counter under the same key. `ALLOW_SAME_KEY=1` overrides, but only for reflashing the same board with its NVS intact.

## Build and flash

```sh
# 1. a key for this node, kept outside the repo (same file the gateway reads)
nodes/gateway/.venv/bin/python nodes/gateway/provision.py --node-id 1 --key-id 1 \
    --header ~/.config/cassini/node_secrets.h

# 2. compile, or compile and upload
nodes/firmware/build.sh
nodes/firmware/build.sh /dev/ttyACM0

# 3. gateway on the same machine
nodes/gateway/.venv/bin/python nodes/gateway/gateway.py --link serial --port /dev/ttyACM0   # or --link ble
```

- `build.sh` uses the Arduino IDE's bundled `arduino-cli` with ESP32 core 3.3.11. The FQBN is `esp32:esp32:esp32s3:CDCOnBoot=cdc,USBMode=hwcdc`.
- Set `EXT_GAS_PRESENT 0` in `config.h` for bench work without the household detector. Otherwise its open contact is a permanent alarm.
- Re-provisioning: always use a **new `--key-id`**, then rebuild and reflash. `build.sh` enforces this for uploads.

## OTA over Wi-Fi (optional, NODES-OTA-1)

`OTA=1` builds add Wi-Fi and the same update mechanism as the canary air-sensor firmware, so a kit already running canary can take this firmware over the air, and later updates need no USB.

- **Endpoints (port 80):**
  - `GET /update`: an upload page that asks for the API token and a `.bin`.
  - `POST /api/ota`: a multipart `.bin` with `Authorization: Bearer <token>`. Without it: 401.
  - `GET /api/status`: device name, firmware, OTA and Wi-Fi state only. It never returns readings or secrets.
- **The default is `OTA=0`:** no Wi-Fi at all, the NODES-2 radio profile. Use `OTA=1` for bench and demo builds only.
- **Local warning during an upload:** it keeps running (CO, gas and the detector drive the LED and buzzer), as on canary. Frames pause until the reboot.
- **Partition table:** `default`, two 1.25 MB app slots, the same as canary. The `OTA=1` image is about 1.23 MB, 93 % of a slot, so keep an eye on the size.
- **Unencrypted:** like canary, HTTP and the bearer token travel in the clear. Use OTA only on a trusted LAN.

**Secrets**, outside the repo, in `~/.config/cassini/ota_secrets.h` (`chmod 600`):
```c
#define OTA_WIFI_SSID "..."
#define OTA_WIFI_PASS "..."
#define OTA_TOKEN "..."          // 12-64 characters
#define OTA_HOSTNAME "cassini-node"
```

**Push:**
```sh
python3 nodes/firmware/ota_push.py --host cassini-node.local --board kit-a            # this firmware, OTA=1
python3 nodes/firmware/ota_push.py --host canary-white.local --board kit-a \
    --token-file ~/.config/cassini/canary.token                                      # first push onto a canary board
```
- `ota_push.py` builds with `OTA=1` (the stage-demo `QUIET=0` by default; use `--quiet 1` for the quiet profile) and uploads the image.
- It records `board=<label>` in `flashed.txt`.
- **Nonce safety:** OTA keeps NVS, so the same key may go to the same board again. A key already flashed to another board, or by USB (board unknown), is refused: provision a new `--key-id`.

## Bring-up diagnostics

Every 5 s the node prints a `# diag` line on USB serial; the gateway ignores it:
```
# diag up=10s rx co=1 radar=5 pms=1 | ok=0x00 co=0 pres=0 pm25=0 t=0.0 rh=0 | mq5=107mV base=113 rel=0 gas=0 | ext_pin=1 alarm=1 | fault=0
```
- **`rx`:** raw bytes received from each sensor UART.
- **`ok`:** the `sensor_ok` mask.
- **`mq5`:** the raw MQ-5 pin voltage.
- **`ext_pin`:** the detector contact level, 1 = open = alarm.
- **`fault`:** the counter fault.

Read it with any serial monitor at 115200, or a one-line pyserial read.

## Verified so far, and what isn't

- ✅ Compiles with zero sketch warnings (`--warnings all`): 621 KB flash (47%), 28 KB RAM.
- ✅ `hosttest/`: the same `frame.c` + Monocypher passes the RFC 8439 §2.8.2 vector on the host. `nodes/gateway/tests/test_firmware_interop.py` opens C-built frames in the Python gateway.
- ✅ `hosttest/countertest`: reboots never reuse a counter, and every storage-failure path stops sending, with the fault latched. Mutation-checked: removing the write check or the open check makes the test fail.
- ✅ `nodes/gateway/tests/test_flash_guard.py`: a second upload of the same (node, key) is refused. Compile-only and failed uploads aren't recorded.
- ✅ **Flashed and running on the kit** (ESP32-S3, 16 MB flash, 8 MB PSRAM, native USB-Serial/JTAG on `/dev/ttyACM0`). Encrypted frames reach `gateway.py --link serial`, verified and assessed. The counter skips a full reserved block on every reboot, so there's no reuse.
- ⏸ **Sensors blocked on the kit's power supply (28 Nov).** With the sensors unpowered, the diag line shows 1–5 bytes per UART since boot, the MQ-5 at about 107 mV (so **no over-voltage at GPIO10**), and the detector contact open, which fails closed (reads as an alarm).
- ❌ **Sensor parsers not yet checked against real frames.** The sensor parsers (ZE03 decimals, LD2410 frame layout, PMS5003T word order) follow the public protocol descriptions and need checking against the real modules.
- ❌ BLE has not been tested against `gateway.py --link ble`.
- ✅ **Sensor decoders checked against known frames** (`hosttest/sensortest.c`, `src/sensors.h`). The ZE03 frame is `FF 86 conc_hi conc_lo gas_id decimals 00 00 checksum`. The old parser read the gas id and decimals as the value, so a clean 0 ppm frame came out as 1024 ppm and the node sat in local DANGER. PMS5003T temperature and humidity are data words 10 and 11; the old parser read words 9 and 10.
- ⚠️ **MQ-5 analog output:** the module runs at 5 V, so divide AO before GPIO10, e.g. 15 kΩ from AO to the pin and 10 kΩ from the pin to GND (×0.4). Keep the pin at 2.5 V or less: at 11 dB attenuation the ESP32-S3 ADC saturates around 2.9 V.
- ⚠️ **Household gas detector:** confirm it has a **dry (NC) relay contact** before wiring it to GPIO11. A detector sold with a "9–12 V pulse" valve output drives voltage, not a contact. Never put that on a 3.3 V pin; use an optocoupler or a relay.
- ⚠️ **Power:** all four sensors run from 5 V. The MQ-5 heater alone draws about 150 mA, and the whole node is roughly 0.45–0.6 A (estimate), which is marginal on a laptop USB port. Feed the sensor rail from its own 5 V supply of 2 A or more, with a common GND.
