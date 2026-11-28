// Frame decoders for the shelter node's UART sensors. Pure C with no Arduino calls, so hosttest/sensortest.c
// checks them against known frames without the board.
#pragma once
#include <stdbool.h>
#include <stdint.h>

// Winsen ZE03-CO active upload, 9 bytes:
//   FF 86 conc_hi conc_lo gas_id decimals 00 00 checksum   (checksum = ~sum(bytes 1..7) + 1)
// gas_id 0x04 is CO; modules older than firmware V2.8 send 0x00. Byte 1 = 0x86 tells it apart from the
// ZE07/ZE08 family, whose frames have the same length, start byte and checksum but a different layout.
static inline bool ze03_parse(const uint8_t b[9], uint16_t *ppm) {
  if (b[0] != 0xFF || b[1] != 0x86) return false;
  uint8_t sum = 0;
  for (int i = 1; i < 8; i++) sum += b[i];
  if ((uint8_t)(~sum + 1) != b[8]) return false;
  if (b[4] != 0x04 && b[4] != 0x00) return false;  // another gas: never report it as CO
  uint32_t raw = (uint32_t)b[2] << 8 | b[3];
  for (uint8_t d = b[5] <= 3 ? b[5] : 0; d; d--) raw /= 10;  // decimals: a finer-resolution part reports tenths
  *ppm = raw > 0xFFFF ? 0xFFFF : (uint16_t)raw;
  return true;
}

// Plantower PMS5003T, 32 bytes: 42 4D, length 28, 13 data words, sum checksum. Data word i sits at bytes
// 4 + 2i. Word 4 = PM2.5 atmospheric (ug/m3), word 10 = temperature x10 (signed), word 11 = humidity x10.
static inline bool pms5003t_parse(const uint8_t b[32], uint16_t *pm25, int16_t *temp_x10, uint16_t *rh_x10) {
  if (b[0] != 0x42 || b[1] != 0x4D || (b[2] << 8 | b[3]) != 28) return false;
  uint16_t sum = 0;
  for (int i = 0; i < 30; i++) sum += b[i];
  if (sum != (uint16_t)(b[30] << 8 | b[31])) return false;
#define PMS_W(i) ((uint16_t)(b[4 + 2 * (i)] << 8 | b[5 + 2 * (i)]))
  *pm25 = PMS_W(4);
  *temp_x10 = (int16_t)PMS_W(10);
  *rh_x10 = PMS_W(11);
#undef PMS_W
  return *temp_x10 >= -300 && *temp_x10 <= 1000 && *rh_x10 <= 1000;  // plausibility: -30..100 C, RH <= 100 %
}
