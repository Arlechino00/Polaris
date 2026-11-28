// The ZE03 and PMS5003T decoders against known frames, including the two the old parser got wrong:
// a clean 0 ppm ZE03 frame decoded as 1024 ppm (gas id and decimals read as the value), and PMS5003T
// temperature/humidity read one word early (1.2 C / 23 % instead of 23.4 C / 48.1 %).
#include <stdio.h>
#include "sensors.h"

static int fails = 0;
#define CHECK(c) do { if (!(c)) { printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); fails++; } } while (0)

static void ze03_fix(uint8_t f[9]) {  // set a frame's checksum
  uint8_t s = 0;
  for (int i = 1; i < 8; i++) s += f[i];
  f[8] = (uint8_t)(~s + 1);
}

int main(void) {
  uint16_t ppm = 0xBEEF;
  const uint8_t zero[9] = {0xFF, 0x86, 0x00, 0x00, 0x04, 0x00, 0x00, 0x00, 0x76};
  CHECK(ze03_parse(zero, &ppm) && ppm == 0);  // the old parser said 1024 here
  const uint8_t mid[9] = {0xFF, 0x86, 0x00, 0x89, 0x04, 0x00, 0x00, 0x00, 0xED};
  CHECK(ze03_parse(mid, &ppm) && ppm == 137);
  const uint8_t full[9] = {0xFF, 0x86, 0x03, 0xE8, 0x04, 0x00, 0x00, 0x00, 0x8B};
  CHECK(ze03_parse(full, &ppm) && ppm == 1000);
  const uint8_t legacy[9] = {0xFF, 0x86, 0x00, 0x2A, 0x00, 0x00, 0x00, 0x00, 0x50};
  CHECK(ze03_parse(legacy, &ppm) && ppm == 42);  // pre-V2.8 module, gas id 0
  uint8_t tenths[9] = {0xFF, 0x86, 0x00, 0xD1, 0x04, 0x01, 0x00, 0x00, 0x00};
  ze03_fix(tenths);
  CHECK(ze03_parse(tenths, &ppm) && ppm == 20);  // 20.9 ppm reported in tenths
  const uint8_t ze07[9] = {0xFF, 0x04, 0x03, 0x01, 0x00, 0x25, 0x13, 0x88, 0x38};
  CHECK(!ze03_parse(ze07, &ppm));  // another Winsen family
  uint8_t so2[9] = {0xFF, 0x86, 0x00, 0x00, 0x2B, 0x01, 0x00, 0x00, 0x00};
  ze03_fix(so2);
  CHECK(!ze03_parse(so2, &ppm));  // another gas is never CO
  const uint8_t corrupt[9] = {0xFF, 0x86, 0x00, 0x89, 0x04, 0x00, 0x00, 0x00, 0x00};
  CHECK(!ze03_parse(corrupt, &ppm));

  const uint8_t pms[32] = {0x42, 0x4D, 0x00, 0x1C, 0x00, 0x04, 0x00, 0x09, 0x00, 0x0B, 0x00, 0x05, 0x00, 0x0C, 0x00, 0x12,
                           0x05, 0xDC, 0x01, 0xA4, 0x00, 0x50, 0x00, 0x0C, 0x00, 0xEA, 0x01, 0xE1, 0x00, 0x00, 0x04, 0x94};
  uint16_t pm25 = 0, rh = 0;
  int16_t t = 0;
  CHECK(pms5003t_parse(pms, &pm25, &t, &rh));
  CHECK(pm25 == 12);  // atmospheric PM2.5 (CF=1 would be 9)
  CHECK(t == 234 && rh == 481);  // 23.4 C, 48.1 %: the old parser read 1.2 C / 23 %
  uint8_t bad[32];
  for (int i = 0; i < 32; i++) bad[i] = pms[i];
  bad[31] ^= 1;
  CHECK(!pms5003t_parse(bad, &pm25, &t, &rh));

  printf(fails ? "sensortest: %d failure(s)\n" : "sensortest: ZE03 and PMS5003T decoders OK\n", fails);
  return fails != 0;
}
