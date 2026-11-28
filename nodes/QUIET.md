# NODES-2: quiet radio profile

Polaris nodes sit in shelters full of civilians. Encryption (NODES-1) already hides **what** a node reports. NODES-2 also reduces what someone listening on the radio can learn **without** the keys: which node is which, how many there are, and when something happens inside.

It lowers the node's fingerprint. It does not make the node invisible: see [What this cannot do](#what-this-cannot-do).

## What a listener learns

| | NODES-1 | NODES-2 |
|---|---|---|
| Readings (gas, CO, occupancy…) | hidden (ChaCha20-Poly1305) | hidden |
| Which node sent a frame | **readable**: node ID in clear | hidden: a 6-byte pseudonym that changes every frame |
| How many nodes there are, and how often each one speaks | **readable** from the node IDs and counters | not from the frames: frames from different nodes, or from one node over time, can't be linked |
| Message type | **partly readable**: frame size varies by type (28–42 B) | hidden: every frame is 47 B |
| That something is happening (an alarm, people arriving) | **visible**: a change triggers a frame, and an alarm repeats every 5 s | hidden in the default profile, except for one frame at the start of an alarm (below) |
| Bluetooth name and address | **readable**: name `N-<node id>`, fixed hardware address | no name; a new random address at each boot |
| Area where a node can be heard | Bluetooth at the default power | Bluetooth at −6 dBm (configurable) |
| That a radio is transmitting, and from where | visible | **still visible** |

## How it works

### 1. No identity on the air (frame version 2)

```
ver (1 B) = 2 | pid (6 B) | ciphertext (24 B) | tag (16 B)  = 47 B
```

- **The pseudonym:**
  - `pid = BLAKE2b-48(key = Kp, message = seq)`, where `Kp = BLAKE2b-256(key = node key, message = "polaris/pid/v2")`.
  - Without the node key, consecutive pseudonyms look random and unrelated. The node ID, key ID and counter no longer appear anywhere in the frame.
- **The nonce** is derived as before (`node_id | key_id | 0 | 0 | seq`), and still never sent. ChaCha20-Poly1305 authenticates `ver | pid`.
- **The gateway** knows every node key and the last counter it accepted from each node. For each key it precomputes the pseudonyms from the oldest counter the replay window still accepts up to 512 past the newest, then finds the node and counter by table lookup (`gateway/pseudonyms.py`).
  - A reboot skips at most 256 counters, which the table covers.
  - An unknown pseudonym triggers a deeper search of 65 536 counters per key, at most once every 5 s, so junk frames can't make the gateway waste CPU.
  - A match is only a candidate. The frame is accepted only if it decrypts with that node's key and counter, and the counter passes the replay check.

### 2. One length for every frame

- Every payload is padded with zeros to 24 B, so every frame is 47 B. The largest message today, `shelter_env` with every field, is 24 B.
- A `0x00` tag ends the fields and is followed only by zeros; anything else is rejected (`bad_padding`). A value byte of zero is never mistaken for padding, because padding is only recognised where a tag would start.
- The cost is airtime: a status update grows from 31 B to 47 B.

### 3. Steady timing (`QUIET=1`, the default)

- **The node sends one frame per slot, every slot.** Slots are 32 s apart on average, with ±30 % jitter (22–42 s), so there is no fixed period to lock onto.
- **Each slot carries the most useful message:** the environment reading when something changed or the shelter is in danger, otherwise a status update that's waiting, otherwise a rotation of environment, status and heartbeat. Nothing is ever sent because something happened, so the rate is the same whether the shelter is calm, filling up or in alarm.
- **No frame at power-on:** the first slot falls at a random moment.
- **Duty cycle:** 32 s is set by the EU868 rule. A 47 B frame is on air for 308 ms at LoRa SF9, so a 1 % duty cycle needs a mean gap of at least 30.8 s; 32 s is 0.96 %.
- **Gateway liveness** still works: any frame counts, and a node is flagged silent after 90 s, while the longest gap is 42 s.

**Alarms are the one deliberate exception.** With `ALARM_IMMEDIATE 1` (the default), the first frame of a new local danger goes out at once. This is life safety: without it, the console could learn of a gas leak up to 42 s late. It is one extra frame per alarm, and the schedule doesn't move. `ALARM_IMMEDIATE 0` makes the alarm wait for its slot. The node's own LED and buzzer react instantly either way.

**For the stage demo,** `QUIET=0 ./build.sh /dev/ttyACM0` builds the NODES-1 behaviour: send on change, and re-report an alarm every 5 s. The engine wants a second reading to mark a shelter unusable, and the audience shouldn't wait 40 s for it. The replay demo (`demo.py replay`) runs its own script and isn't affected.

### 4. Bluetooth

- **No device name.** It used to be `N-<node id>`.
- **A random static address at each boot,** instead of the chip's fixed hardware address. The gateway finds nodes by service UUID and tells them apart by their frames, not by address.
- **Transmit power −6 dBm** (`BLE_TX_POWER` in `config.h`). Use the lowest level that still reaches the gateway; raise it if the gateway misses frames.
- **The service UUID is still advertised,** because the gateway uses it to find nodes. It is the same for every node, so it shows "a Polaris node is here" but not which one.

## What this cannot do

- **A transmitter can be found.** Direction finding locates any radio that transmits, whatever its content, length or timing. Low power shrinks the area it can be heard from; nothing in software hides it. Hiding from direction finding needs different hardware (spread spectrum, very low power, directional antennas) and is out of scope.
- **Hardware RF fingerprints remain.** Every radio chip has small analogue imperfections that a well-equipped listener can measure.
- **The rate is constant, which is itself a signature.** A steady 32 s rhythm says "something is here" even if it says nothing about what. That's the price of hiding events.
- **The first alarm frame is off-schedule** (unless `ALARM_IMMEDIATE 0`).
- **Bluetooth connections are visible** while the gateway is connected, though they don't carry the node's identity.
- **The legacy path:** the gateway still accepts version-1 frames, so a board flashed before NODES-2 keeps working. It prints a warning once per node. Reflash every node to get the protections above.

In the pitch, describe this as **reducing what the radio gives away**, not as making nodes undetectable.

## Settings (`firmware/shelter_node/config.h`)

| Setting | Default | |
|---|---|---|
| `QUIET` | 1 | 0 = NODES-1 reporting, for the stage demo (`QUIET=0 ./build.sh …`) |
| `SLOT_MS` / `SLOT_JITTER` | 32000 / 0.3 | mean gap and its spread |
| `ALARM_IMMEDIATE` | 1 | the first frame of a danger goes out at once |
| `FRAME_V2` | 1 | 0 = version-1 frames, for a gateway older than NODES-2 |
| `BLE_TX_POWER` | `ESP_PWR_LVL_N6` | −24 to +9 dBm |
| `BLE_RANDOM_ADDR` | 1 | a new random address at each boot |

## Checked

- **C and Python agree byte for byte** (`gateway/tests/test_firmware_interop.py`): the firmware's frames, sealed with Monocypher, open in the gateway, and both sides compute the same pseudonym.
- **`gateway/tests/test_quiet.py`:**
  - every message type is 47 B;
  - no node ID or counter appears in the frame, and consecutive pseudonyms differ;
  - replays are rejected, also after a restart;
  - out-of-order frames within the window are accepted once;
  - a reboot jump and a far jump (found by the deep search, which is rate-limited);
  - tampered frames and wrong keys are rejected;
  - a key added while the gateway runs is picked up;
  - version-1 frames are still accepted, with a warning;
  - the IFACE-2 event is identical for both versions.
- **End to end over UDP:** the simulated S1 alarm is 7 frames of 47 B, all accepted, assessed and escalated.
- **Firmware:** both profiles compile for the ESP32-S3 with no warnings in our code.
- **Not checked on hardware:** the kit's sensor power issue is still open, so the slot timing, the Bluetooth address and the transmit power haven't been observed on the board yet. Next step: reflash the kit (`ALLOW_SAME_KEY=1 ./build.sh /dev/ttyACM0`), then confirm with a Bluetooth scanner that there is no name and a new address after each reboot, and that the gaps fall between 22 and 42 s.

## Not done yet

- **LoRa transmit power.** The kit has no LoRa radio. When a node gets one, set its power from the gateway's measured link margin: the lowest that still gets through.
- **The console's own traffic.** Resolved in UI-1 (`CASSINI_OFFLINE=1`): the console loads basemap, terrain, and satellite layers from local files and disables the RainViewer rain toggle, making zero external HTTP requests (`/api/source` reports `offline: true`).
