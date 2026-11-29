// NODES-OTA-1: see ota.h. Compiled to nothing unless OTA=1.
#include "config.h"
#if OTA
#include <Arduino.h>
#include <BLEDevice.h>
#include <ESPmDNS.h>
#include <Update.h>
#include <WebServer.h>
#include <WiFi.h>

#include "ota.h"
#include "src/ota_auth.h"

#if __has_include("ota_secrets.h")
#include "ota_secrets.h"  // OTA_WIFI_SSID, OTA_WIFI_PASS, OTA_TOKEN, OTA_HOSTNAME: outside the repo
#else
#error "ota_secrets.h missing: see nodes/firmware/README.md (OTA), kept in ~/.config/cassini/"
#endif

static WebServer server(80);
static void (*safety_hook)() = nullptr;
static bool authorized = false, failed = false, active = false, mdns_up = false, ble_stopped = false;
static char error_text[96] = "";
static uint32_t reboot_at = 0, last_chunk_ms = 0;

static const char UPDATE_PAGE[] PROGMEM = R"html(<!doctype html><html><head><meta charset="utf-8"><title>Shelter node update</title></head><body><h1>Firmware update</h1><form id="update"><label>API token <input id="token" type="password" required></label><br><label>Firmware (.bin) <input id="firmware" type="file" accept=".bin,application/octet-stream" required></label><br><button>Upload</button></form><pre id="result"></pre><script>const form=document.getElementById('update');const result=document.getElementById('result');form.addEventListener('submit',async event=>{event.preventDefault();const file=document.getElementById('firmware').files[0];if(!file){return;}const data=new FormData();data.append('firmware',file);result.textContent='Preparing…';try{const auth={Authorization:'Bearer '+document.getElementById('token').value};const prep=await fetch('/api/ota/prepare',{method:'POST',headers:auth});if(!prep.ok){result.textContent=await prep.text();return;}await new Promise(r=>setTimeout(r,1500));result.textContent='Uploading…';const response=await fetch('/api/ota',{method:'POST',headers:{Authorization:'Bearer '+document.getElementById('token').value},body:data});result.textContent=await response.text();}catch(error){result.textContent=String(error);}});</script></body></html>)html";

static void send_json_error(int code, const char *err, const char *message) {
  char body[160];
  snprintf(body, sizeof body, "{\"error\":\"%s\",\"message\":\"%s\"}", err, message);
  server.send(code, "application/json", body);
}

static void on_status() {  // unauthenticated: device and link state only, never readings or secrets
  char body[256];
  snprintf(body, sizeof body,
           "{\"device\":{\"name\":\"%s\",\"firmware\":\"%s\"},\"ota\":{\"in_progress\":%s},"
           "\"wifi\":{\"connected\":%s,\"rssi\":%d,\"ip\":\"%s\"}}",
           OTA_HOSTNAME, FW_VERSION, active ? "true" : "false", WiFi.isConnected() ? "true" : "false",
           WiFi.isConnected() ? (int)WiFi.RSSI() : 0, WiFi.localIP().toString().c_str());
  server.send(200, "application/json", body);
}

// With BLE running, ESP-IDF forces Wi-Fi modem sleep: ~80 ms average latency, and a 1.2 MB upload
// stalls or resets. Stopping BLE and modem sleep mid-transfer can drop the connection, so clients
// call POST /api/ota/prepare first; an unprepared upload still works, slowly. Once BLE is stopped
// the node always reboots (after the upload, or after 60 s without one), which brings BLE back.
static void stop_ble_for_upload() {
  if (ble_stopped) return;
  BLEDevice::deinit(false);
  ble_stopped = true;
  WiFi.setSleep(false);
}

static void on_prepare() {
  if (!ota_bearer_ok(server.header("Authorization").c_str(), OTA_TOKEN))
    return send_json_error(401, "unauthorized", "Missing or invalid bearer token");
  stop_ble_for_upload();
  last_chunk_ms = millis();
  Serial.println("# ota: prepared, BLE paused until reboot");
  server.send(200, "application/json", "{\"ok\":true,\"prepared\":true}");
}

static void fail(const char *what) {
  if (failed) return;
  failed = true;
  snprintf(error_text, sizeof error_text, "%s: %s", what, Update.errorString());
  if (Update.isRunning()) Update.abort();
}

// Called by WebServer for each piece of the multipart body, before on_ota_done().
static void on_ota_upload() {
  HTTPUpload &up = server.upload();
  last_chunk_ms = millis();
  if (up.status == UPLOAD_FILE_START) {
    authorized = ota_bearer_ok(server.header("Authorization").c_str(), OTA_TOKEN);
    failed = false;
    error_text[0] = '\0';
    if (!authorized) return;  // the body is still read and dropped; on_ota_done answers 401
    active = true;
    Serial.println(ble_stopped ? "# ota: upload started (prepared)" : "# ota: upload started without prepare (slow)");
    if (!Update.begin(UPDATE_SIZE_UNKNOWN, U_FLASH)) fail("Unable to start firmware update");
  } else if (up.status == UPLOAD_FILE_WRITE) {
    if (authorized && !failed && Update.write(up.buf, up.currentSize) != up.currentSize) fail("Write failed");
  } else if (up.status == UPLOAD_FILE_END) {
    if (authorized && !failed && !Update.end(true)) fail("Image rejected");
  } else if (up.status == UPLOAD_FILE_ABORTED) {
    if (authorized) fail("Firmware upload interrupted");
  }
  if (safety_hook) safety_hook();  // the alarm keeps running through the upload
}

static void on_ota_done() {
  active = false;
  if (!authorized) return send_json_error(401, "unauthorized", "Missing or invalid bearer token");
  if (failed) {
    Serial.printf("# ota: failed, %s\n", error_text);
    send_json_error(500, "ota_failed", error_text);
    if (ble_stopped) reboot_at = millis() + 750;  // BLE was stopped: a restart brings it back
    return;
  }
  Serial.println("# ota: image accepted, rebooting");
  server.sendHeader("Connection", "close");
  server.send(200, "text/plain", "Update OK, rebooting\n");
  reboot_at = millis() + 750;  // let the response leave before the restart
}

void ota_begin(void (*safety)()) {
  safety_hook = safety;
  WiFi.mode(WIFI_STA);
  WiFi.setHostname(OTA_HOSTNAME);
  WiFi.setAutoReconnect(true);
  WiFi.begin(OTA_WIFI_SSID, OTA_WIFI_PASS);  // modem sleep stays on: required next to BLE
  static const char *keep[] = {"Authorization"};
  server.collectHeaders(keep, 1);
  server.on("/update", HTTP_GET, [] { server.send_P(200, "text/html", UPDATE_PAGE); });
  server.on("/api/status", HTTP_GET, on_status);
  server.on("/api/ota/prepare", HTTP_POST, on_prepare);
  server.on("/api/ota", HTTP_POST, on_ota_done, on_ota_upload);
  server.onNotFound([] { send_json_error(404, "not_found", "No such endpoint"); });
  server.begin();
  Serial.printf("# ota: wifi joining, http on :80 as %s.local\n", OTA_HOSTNAME);
}

void ota_loop() {
  if (WiFi.isConnected() && !mdns_up) {
    mdns_up = MDNS.begin(OTA_HOSTNAME);
    if (mdns_up) MDNS.addService("http", "tcp", 80);
    Serial.printf("# ota: wifi up %s, mdns %s\n", WiFi.localIP().toString().c_str(), mdns_up ? "ok" : "failed");
  }
  server.handleClient();
  if (reboot_at && (int32_t)(millis() - reboot_at) >= 0) ESP.restart();
  // A client that vanished mid-upload never reaches on_ota_done: restart so BLE comes back.
  if (ble_stopped && !reboot_at && millis() - last_chunk_ms > (active ? 15000u : 60000u)) ESP.restart();
}

bool ota_active() { return active; }
bool ota_ble_stopped() { return ble_stopped; }
#endif
