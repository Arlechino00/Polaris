// The OTA bearer check (NODES-OTA-1): only "Bearer <exact token>" authorises.
#include <stdio.h>
#include "ota_auth.h"

static int fails = 0;
#define CHECK(c) do { if (!(c)) { printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); fails++; } } while (0)

int main(void) {
  const char *tok = "correct-horse-battery";
  CHECK(ota_bearer_ok("Bearer correct-horse-battery", tok));
  CHECK(!ota_bearer_ok("Bearer correct-horse-batter", tok));    // a prefix
  CHECK(!ota_bearer_ok("Bearer correct-horse-batteryX", tok));  // longer
  CHECK(!ota_bearer_ok("Bearer Correct-horse-battery", tok));   // case matters
  CHECK(!ota_bearer_ok("bearer correct-horse-battery", tok));   // scheme is exact
  CHECK(!ota_bearer_ok("correct-horse-battery", tok));          // no scheme
  CHECK(!ota_bearer_ok("Bearer ", tok));
  CHECK(!ota_bearer_ok("", tok));
  CHECK(!ota_bearer_ok(NULL, tok));
  CHECK(!ota_bearer_ok("Bearer short", "short"));               // a token under 12 chars never authorises
  CHECK(!ota_bearer_ok("Bearer ", ""));                         // nor an empty one
  if (!fails) printf("otaauthtest: ok\n");
  return fails != 0;
}
