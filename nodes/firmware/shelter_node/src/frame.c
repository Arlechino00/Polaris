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

size_t frame_seal_v2(uint8_t *out, const uint8_t key[32], uint16_t node_id, uint8_t key_id,
                     uint32_t seq, const payload_t *p) {
  if (p->overflow || p->n == 0 || p->n > PLAIN_V2) return 0;

  // Pseudonym: a separate key Kp, then a keyed hash of the counter. Only a holder of the
  // node key can link two frames to one node.
  static const uint8_t label[] = "polaris/pid/v2";
  uint8_t kp[32];
  crypto_blake2b_keyed(kp, sizeof kp, key, 32, label, sizeof label - 1);
  uint8_t s[4] = {(uint8_t)(seq >> 24), (uint8_t)(seq >> 16), (uint8_t)(seq >> 8), (uint8_t)seq};
  out[0] = FRAME_VERSION2;
  crypto_blake2b_keyed(out + 1, FRAME_PID, kp, sizeof kp, s, sizeof s);
  crypto_wipe(kp, sizeof kp);

  uint8_t plain[PLAIN_V2] = {0};  // zero padding: a 0x00 tag ends the fields
  memcpy(plain, p->b, p->n);
  uint8_t nonce[12] = {(uint8_t)(node_id >> 8), (uint8_t)node_id, key_id, 0, 0, 0, 0, 0, s[0], s[1], s[2], s[3]};

  crypto_aead_ctx ctx;
  crypto_aead_init_ietf(&ctx, key, nonce);
  // crypto_aead_write(ctx, cipher_text, mac, ad, ad_size, plain_text, size): ciphertext first, then the tag.
  crypto_aead_write(&ctx, out + 1 + FRAME_PID, out + 1 + FRAME_PID + PLAIN_V2, out, 1 + FRAME_PID, plain, PLAIN_V2);
  crypto_wipe(&ctx, sizeof ctx);
  crypto_wipe(plain, sizeof plain);
  return FRAME_V2;
}
