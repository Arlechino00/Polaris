// NODES frame format, C side. Mirrors nodes/gateway/frame.py byte for byte.
//
// Version 2 (NODES-2, frame_seal_v2): no node id or counter on air, one length for every frame.
//   ver u8 = 2 | pid 6 B | ciphertext of the payload zero-padded to 24 B | tag 16 B  = 47 B
//   pid = BLAKE2b-48(key = Kp, seq u32 BE), Kp = BLAKE2b-256(key = node key, "polaris/pid/v2")
//   AAD = ver | pid; nonce as in version 1. See nodes/QUIET.md.
//
// Version 1 (legacy, frame_seal):
//   header (8 B, AAD): ver u8 | node_id u16 | key_id u8 | seq u32   (big-endian)
//   ciphertext       : msg_type u8 + TLV fields (tag u8 + fixed-size value)
//   tag (16 B)       : ChaCha20-Poly1305, RFC 8439 (Monocypher IETF mode)
//   nonce (12 B)     : node_id | key_id | dir=0 | 0x00000000 | seq   (derived, never sent)
//
// Plain C so the same file builds on the ESP32 and in nodes/firmware/hosttest.
#pragma once
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define FRAME_VERSION 1
#define FRAME_HEADER 8
#define FRAME_TAG 16
#define FRAME_MAX 51  // one LoRaWAN EU868 SF10-12 payload
#define PLAIN_MAX (FRAME_MAX - FRAME_HEADER - FRAME_TAG)
#define FRAME_VERSION2 2
#define FRAME_PID 6
#define PLAIN_V2 24
#define FRAME_V2 (1 + FRAME_PID + PLAIN_V2 + FRAME_TAG)  // 47 B, every frame

enum msg_type {
  MSG_HEARTBEAT = 0x01,
  MSG_SHELTER_STATUS = 0x02,
  MSG_SHELTER_ENV = 0x03,
  MSG_ROAD_BLOCKED = 0x04,
  MSG_DEBRIS = 0x05,
  MSG_PASSAGE_CONFIRMED = 0x06,
  MSG_MEDPOINT_STATUS = 0x07,
  MSG_ROUTE_VERDICT = 0x08,
  MSG_GNSS_INTERFERENCE = 0x09,
};

// Field tags. Sizes are fixed per tag; keep in sync with FIELDS in frame.py.
enum field_tag {
  F_CO_PPM = 0x01,       // u16
  F_CO2_PPM = 0x02,      // u16
  F_GAS = 0x03,          // u8 bool
  F_GAS_REL = 0x04,      // u8, % rise over baseline (never ppm)
  F_GAS_ALARM = 0x05,    // u8 bool, certified detector contact
  F_PM25 = 0x06,         // u16 ug/m3
  F_TEMP_C = 0x07,       // i16, x10
  F_RH = 0x08,           // u8 %
  F_WATER = 0x09,        // u8 bool
  F_DOOR = 0x0A,         // u8 enum open/locked
  F_POWER = 0x0B,        // u8 enum ok/lost
  F_PRESENCE = 0x0C,     // u8 enum none/moving/still/moving_still
  F_SMOKE = 0x0D,        // u8 bool
  F_SPACE_LEFT = 0x10,   // u16
  F_CAPACITY = 0x11,     // u16
  F_EDGE_REF = 0x20,     // u16
  F_VERDICT = 0x21,      // u8 enum clear/blocked/unsure
  F_CONF = 0x22,         // u8 0-100
  F_CN0_DROP_DB = 0x30,  // u8
  F_AGC_DROP = 0x31,     // u8
  F_UPTIME_S = 0x40,     // u32
  F_BATT_PCT = 0x41,     // u8
  F_RESET_REASON = 0x42, // u8, esp_reset_reason_t
  F_SENSOR_OK = 0x43,    // u8 bitmask, see SENSOR_* in the sketch
  F_BATT_MV = 0x44,      // u16
};

typedef struct {
  uint8_t b[PLAIN_MAX];
  size_t n;
  int overflow;  // set if a field did not fit; frame_seal then refuses
} payload_t;

void payload_begin(payload_t *p, uint8_t msg_type);
void payload_u8(payload_t *p, uint8_t tag, uint8_t v);
void payload_u16(payload_t *p, uint8_t tag, uint16_t v);
void payload_i16(payload_t *p, uint8_t tag, int16_t v);
void payload_u32(payload_t *p, uint8_t tag, uint32_t v);

// Seals one frame into out (>= FRAME_MAX bytes). Returns its length, or 0 on overflow.
size_t frame_seal(uint8_t *out, const uint8_t key[32], uint16_t node_id, uint8_t key_id,
                  uint32_t seq, const payload_t *p);

// Version 2. Returns FRAME_V2, or 0 if the payload is empty, overflowed or longer than PLAIN_V2.
size_t frame_seal_v2(uint8_t *out, const uint8_t key[32], uint16_t node_id, uint8_t key_id,
                     uint32_t seq, const payload_t *p);

#ifdef __cplusplus
}
#endif
