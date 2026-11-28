// Host-side check that the firmware's C frame code matches the Python gateway.
//   1. RFC 8439 §2.8.2 AEAD vector through Monocypher's IETF mode.
//   2. Seals frames with a fixed test key and prints them as hex, one per line,
//      for nodes/gateway/tests/test_firmware_interop.py to open.
#include <stdio.h>
#include <string.h>

#include "frame.h"
#include "monocypher.h"

static void hex(const uint8_t *b, size_t n) {
  for (size_t i = 0; i < n; i++) printf("%02x", b[i]);
  printf("\n");
}

static int rfc8439(void) {
  uint8_t key[32], nonce[12] = {0x07, 0, 0, 0, 0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47};
  uint8_t aad[12] = {0x50, 0x51, 0x52, 0x53, 0xc0, 0xc1, 0xc2, 0xc3, 0xc4, 0xc5, 0xc6, 0xc7};
  const char *pt =
      "Ladies and Gentlemen of the class of '99: If I could offer you only one tip "
      "for the future, sunscreen would be it.";
  for (int i = 0; i < 32; i++) key[i] = (uint8_t)(0x80 + i);
  size_t n = strlen(pt);
  uint8_t ct[128], mac[16];
  crypto_aead_ctx ctx;
  crypto_aead_init_ietf(&ctx, key, nonce);
  crypto_aead_write(&ctx, ct, mac, aad, sizeof aad, (const uint8_t *)pt, n);
  static const uint8_t want_ct16[16] = {0xd3, 0x1a, 0x8d, 0x34, 0x64, 0x8e, 0x60, 0xdb,
                                        0x7b, 0x86, 0xaf, 0xbc, 0x53, 0xef, 0x7e, 0xc2};
  static const uint8_t want_tag[16] = {0x1a, 0xe1, 0x0b, 0x59, 0x4f, 0x09, 0xe2, 0x6a,
                                       0x7e, 0x90, 0x2e, 0xcb, 0xd0, 0x60, 0x06, 0x91};
  return memcmp(ct, want_ct16, 16) == 0 && memcmp(mac, want_tag, 16) == 0;
}

int main(void) {
  if (!rfc8439()) {
    fprintf(stderr, "RFC 8439 vector FAILED\n");
    return 1;
  }
  printf("RFC8439 OK\n");

  uint8_t key[32], out[FRAME_MAX];
  for (int i = 0; i < 32; i++) key[i] = (uint8_t)i;
  payload_t p;

  payload_begin(&p, MSG_SHELTER_ENV);
  payload_u16(&p, F_CO_PPM, 61);
  payload_u8(&p, F_GAS, 1);
  payload_u8(&p, F_GAS_REL, 88);
  payload_u8(&p, F_GAS_ALARM, 1);
  payload_u16(&p, F_PM25, 22);
  payload_i16(&p, F_TEMP_C, -34);
  payload_u8(&p, F_RH, 75);
  payload_u8(&p, F_PRESENCE, 2);
  hex(out, frame_seal(out, key, 1, 1, 0x01020304, &p));

  payload_begin(&p, MSG_HEARTBEAT);
  payload_u32(&p, F_UPTIME_S, 3600);
  payload_u8(&p, F_RESET_REASON, 1);
  payload_u8(&p, F_SENSOR_OK, 0x1f);
  hex(out, frame_seal(out, key, 1, 1, 42, &p));

  payload_begin(&p, MSG_SHELTER_STATUS);
  payload_u16(&p, F_SPACE_LEFT, 0);
  payload_u16(&p, F_CAPACITY, 120);
  hex(out, frame_seal(out, key, 1, 1, 43, &p));

  // Overflow must be refused, never truncated.
  payload_begin(&p, MSG_SHELTER_ENV);
  for (int i = 0; i < 10; i++) payload_u16(&p, F_CO_PPM, 1);
  printf("overflow=%zu\n", frame_seal(out, key, 1, 1, 44, &p));

  // NODES-2 frames (frame_seal_v2): same payloads, opened by frame.py's open_v2.
  payload_begin(&p, MSG_SHELTER_ENV);
  payload_u16(&p, F_CO_PPM, 61);
  payload_u8(&p, F_GAS, 1);
  payload_u8(&p, F_GAS_REL, 88);
  payload_u8(&p, F_GAS_ALARM, 1);
  payload_u16(&p, F_PM25, 22);
  payload_i16(&p, F_TEMP_C, -34);
  payload_u8(&p, F_RH, 75);
  payload_u8(&p, F_PRESENCE, 2);
  hex(out, frame_seal_v2(out, key, 1, 1, 0x01020304, &p));

  payload_begin(&p, MSG_SHELTER_STATUS);  // short payload, last value byte 0x00
  payload_u16(&p, F_CAPACITY, 120);
  payload_u8(&p, F_GAS, 0);
  hex(out, frame_seal_v2(out, key, 1, 1, 45, &p));

  // 25 B of payload: fits version 1, too long for the padded version-2 size.
  payload_begin(&p, MSG_SHELTER_ENV);
  for (int i = 0; i < 8; i++) payload_u16(&p, F_CO_PPM, 1);
  printf("v2over=%zu\n", frame_seal_v2(out, key, 1, 1, 46, &p));
  return 0;
}
