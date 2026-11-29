// NODES-OTA-1: optional Wi-Fi OTA, the same mechanism as the canary air sensor
// (GET /update page, POST /api/ota multipart .bin with "Authorization: Bearer <token>",
// GET /api/status). Built only with OTA=1; the default build has no Wi-Fi at all.
#ifndef SHELTER_OTA_H
#define SHELTER_OTA_H

#include <stdint.h>

// `safety` runs the local warning (sensors -> LED and buzzer). It is called for every
// chunk of an upload, so an OTA never mutes a danger alarm while loop() is blocked.
void ota_begin(void (*safety)());
void ota_loop();
bool ota_active();
// True once an authenticated upload has stopped BLE (see ota.cpp); cleared only by the reboot.
bool ota_ble_stopped();

#endif
