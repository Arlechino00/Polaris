// Frame counter that can never hand out a seq twice under the same key.
// Counters are reserved RESERVE ahead in persistent storage before use. Any storage
// failure latches `fault`, after which counter_next() refuses forever: the node must
// stop transmitting rather than risk a reused nonce.
// Plain C with injected storage, so nodes/firmware/hosttest can exercise the failure paths.
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
  void *ctx;
  bool (*open)(void *ctx);
  bool (*get)(void *ctx, uint32_t *out);  // false if absent; *out untouched
  size_t (*put)(void *ctx, uint32_t v);   // bytes written, 0 on failure
} counter_store_t;

typedef struct {
  counter_store_t store;
  uint32_t reserve;
  uint32_t seq, reserved;
  bool fault;
  const char *why;  // reason for the fault, for the log
} counter_t;

void counter_init(counter_t *c, counter_store_t store, uint32_t reserve);
bool counter_next(counter_t *c, uint32_t *out);

#ifdef __cplusplus
}
#endif
