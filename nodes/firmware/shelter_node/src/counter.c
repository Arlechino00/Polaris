#include "counter.h"

static void fail(counter_t *c, const char *why) {
  c->fault = true;
  c->why = why;
}

static bool commit(counter_t *c, uint32_t hi) {
  uint32_t back = 0;
  if (c->store.put(c->store.ctx, hi) != sizeof hi || !c->store.get(c->store.ctx, &back) || back != hi) {
    fail(c, "counter reservation not saved");
    return false;
  }
  c->reserved = hi;
  return true;
}

void counter_init(counter_t *c, counter_store_t store, uint32_t reserve) {
  c->store = store;
  c->reserve = reserve;
  c->seq = c->reserved = 0;
  c->fault = false;
  c->why = 0;
  if (!store.open(store.ctx)) {
    // Never fall back to 0: that restarts the counter under the same key.
    fail(c, "storage unavailable");
    return;
  }
  uint32_t hi = 0;
  store.get(store.ctx, &hi);  // absent on first boot: start at 0
  if (hi > UINT32_MAX - reserve) {
    fail(c, "counter exhausted; provision a new key id");
    return;
  }
  c->seq = hi;  // skip anything that may have been handed out before the reboot
  commit(c, hi + reserve);
}

bool counter_next(counter_t *c, uint32_t *out) {
  if (c->fault) return false;
  if (c->seq + 1 > c->reserved) {
    if (c->reserved > UINT32_MAX - c->reserve) {
      fail(c, "counter exhausted; provision a new key id");
      return false;
    }
    if (!commit(c, c->reserved + c->reserve)) return false;  // commit before use
  }
  *out = ++c->seq;
  return true;
}
