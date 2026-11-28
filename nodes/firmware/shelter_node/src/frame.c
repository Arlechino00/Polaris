#include "frame.h"

#include <string.h>

#include "monocypher.h"

static void put(payload_t *p, const uint8_t *bytes, size_t n) {
  if (p->n + n > PLAIN_MAX) {
    p->overflow = 1;
    return;
  }
  memcpy(p->b + p->n, bytes, n);
  p->n += n;
}

void payload_begin(payload_t *p, uint8_t msg_type) {
  p->n = 0;
  p->overflow = 0;
  put(p, &msg_type, 1);
}

void payload_u8(payload_t *p, uint8_t tag, uint8_t v) {
  uint8_t b[2] = {tag, v};
  put(p, b, 2);
}

void payload_u16(payload_t *p, uint8_t tag, uint16_t v) {
  uint8_t b[3] = {tag, (uint8_t)(v >> 8), (uint8_t)v};
  put(p, b, 3);
}

void payload_i16(payload_t *p, uint8_t tag, int16_t v) { payload_u16(p, tag, (uint16_t)v); }

void payload_u32(payload_t *p, uint8_t tag, uint32_t v) {
  uint8_t b[5] = {tag, (uint8_t)(v >> 24), (uint8_t)(v >> 16), (uint8_t)(v >> 8), (uint8_t)v};
  put(p, b, 5);
}

size_t frame_seal(uint8_t *out, const uint8_t key[32], uint16_t node_id, uint8_t key_id,
                  uint32_t seq, const payload_t *p) {
  if (p->overflow || p->n == 0) return 0;

  uint8_t *h = out;
  h[0] = FRAME_VERSION;
  h[1] = (uint8_t)(node_id >> 8);
  h[2] = (uint8_t)node_id;
  h[3] = key_id;
  h[4] = (uint8_t)(seq >> 24);
  h[5] = (uint8_t)(seq >> 16);
  h[6] = (uint8_t)(seq >> 8);
  h[7] = (uint8_t)seq;

  uint8_t nonce[12] = {h[1], h[2], key_id, 0 /* dir: uplink */, 0, 0, 0, 0, h[4], h[5], h[6], h[7]};

  // Monocypher's stream API re-keys after each message, so init fresh every frame:
  // a single write on a fresh context is plain RFC 8439 ChaCha20-Poly1305.
  crypto_aead_ctx ctx;
  crypto_aead_init_ietf(&ctx, key, nonce);
  crypto_aead_write(&ctx, out + FRAME_HEADER, out + FRAME_HEADER + p->n, h, FRAME_HEADER, p->b, p->n);
  crypto_wipe(&ctx, sizeof ctx);
  return FRAME_HEADER + p->n + FRAME_TAG;
}
