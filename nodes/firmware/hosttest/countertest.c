// Host test for src/counter.c: a seq is never handed out twice, across reboots, and any
// storage failure stops all further counters. Prints "COUNTER OK" on success.
#include <stdio.h>
#include <string.h>

#include "counter.h"

typedef struct {
  bool present, open_ok;
  uint32_t value;
  int puts, fail_put_at;  // 1-based put index that fails; 0 = never
  bool lie;               // put reports success but the value doesn't stick
} fake_t;

static bool f_open(void *c) { return ((fake_t *)c)->open_ok; }
static bool f_get(void *c, uint32_t *out) {
  fake_t *f = c;
  if (!f->present) return false;
  *out = f->value;
  return true;
}
static size_t f_put(void *c, uint32_t v) {
  fake_t *f = c;
  f->puts++;
  if (f->fail_put_at && f->puts == f->fail_put_at) return 0;
  if (!f->lie) {
    f->value = v;
    f->present = true;
  }
  return sizeof v;
}

static counter_store_t store(fake_t *f) { return (counter_store_t){f, f_open, f_get, f_put}; }

static int fails = 0;
#define CHECK(cond)                                                \
  do {                                                             \
    if (!(cond)) {                                                 \
      fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
      fails++;                                                     \
    }                                                              \
  } while (0)

int main(void) {
  counter_t c;
  uint32_t s, last = 0;

  // Fresh device: seqs 1..n, crossing several reservation blocks, strictly increasing.
  fake_t f = {.open_ok = true};
  counter_init(&c, store(&f), 4);
  CHECK(!c.fault);
  for (int i = 0; i < 10; i++) {
    CHECK(counter_next(&c, &s));
    CHECK(s == last + 1);
    last = s;
  }

  // Reboot: the next seq is above everything handed out before (no reuse).
  counter_t c2;
  counter_init(&c2, store(&f), 4);
  CHECK(counter_next(&c2, &s));
  CHECK(s > last);

  // NVS can't open: never start from 0, send nothing.
  fake_t closed = {.open_ok = false, .present = true, .value = 500};
  counter_init(&c, store(&closed), 4);
  CHECK(c.fault && !counter_next(&c, &s));

  // The initial reservation fails: nothing is ever sent.
  fake_t first = {.open_ok = true, .fail_put_at = 1};
  counter_init(&c, store(&first), 4);
  CHECK(c.fault && !counter_next(&c, &s));

  // A later reservation fails: the current block is used up, then it stops for good.
  fake_t later = {.open_ok = true, .fail_put_at = 2};
  counter_init(&c, store(&later), 3);
  int sent = 0;
  while (sent < 100 && counter_next(&c, &s)) sent++;
  CHECK(sent == 3 && c.fault);
  later.fail_put_at = 0;  // storage recovers: the latch must hold anyway
  CHECK(!counter_next(&c, &s));

  // Storage claims success but the value didn't land (read-back mismatch).
  fake_t liar = {.open_ok = true, .present = true, .value = 7, .lie = true};
  counter_init(&c, store(&liar), 4);
  CHECK(c.fault && !counter_next(&c, &s));

  // Exhausted counter space: refuse, ask for a new key id.
  fake_t full = {.open_ok = true, .present = true, .value = UINT32_MAX - 2};
  counter_init(&c, store(&full), 4);
  CHECK(c.fault && !counter_next(&c, &s));

  if (fails) return 1;
  printf("COUNTER OK\n");
  return 0;
}
