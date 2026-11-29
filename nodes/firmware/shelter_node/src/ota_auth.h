// NODES-OTA-1: the bearer-token check for the OTA endpoint, in plain C so hosttest/ can run it.
#ifndef OTA_AUTH_H
#define OTA_AUTH_H

#include <stddef.h>
#include <string.h>

#define OTA_TOKEN_MIN 12
#define OTA_TOKEN_MAX 64

// 1 when `header` is exactly "Bearer <token>". The comparison takes the same time
// whatever the mismatch, so response timing does not leak the token. A token outside
// 12-64 characters never authorises (it is a build mistake, not a usable secret).
static inline int ota_bearer_ok(const char *header, const char *token) {
  if (!header || !token) return 0;
  size_t tlen = strlen(token);
  if (tlen < OTA_TOKEN_MIN || tlen > OTA_TOKEN_MAX) return 0;
  if (strncmp(header, "Bearer ", 7) != 0) return 0;
  const char *got = header + 7;
  size_t glen = strlen(got);
  unsigned char diff = (unsigned char)(glen != tlen);
  for (size_t i = 0; i < tlen; i++) diff |= (unsigned char)(token[i] ^ (i < glen ? got[i] : 0));
  return diff == 0;
}

#endif
