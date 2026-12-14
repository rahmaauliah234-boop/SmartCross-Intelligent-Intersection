/*
 * SmartCross - Firmware ESP32 untuk maket demonstrasi, bukan pengendali jalan umum.
 * Pemetaan default mengikuti firmware PlatformIO dalam ZIP asli.
 * Pastikan fungsi kabel sebenarnya sebelum mengubah GPIO atau memasang daya.
 */
#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include "secrets.h"

// KONFIGURASI KONEKSI
// KONFIGURASI KONEKSI
const char* ssid = LAPTOP;
const char* password = 123456789;

const char* LAPTOP_IP = "192.168.137.1";
const int SERVER_PORT = 5000;

const char* API_TOKEN = twrbmJ6pojLxv-n1-EeMax-_X_awfgd12TAmf7pOQmQ;

// Harus sama dengan SMARTCROSS_API_TOKEN di backend Flask
const char* API_TOKEN = "SmartCross_API_Token_2026_Rahma";

const String serverUrl = String("http://") + LAPTOP_IP + ":" +
                         String(SERVER_PORT) + "/api/readings";
// GPIO sesuai firmware Visual Studio Code yang dikirim (belum terverifikasi fisik).
#define PIN_IR_A       19
#define PIN_IR_B       14
#define LED_A_RED      21
#define LED_A_YELLOW   22
#define LED_A_GREEN    23
#define LED_B_RED      25
#define LED_B_YELLOW   26
#define LED_B_GREEN    27

// HIGH untuk modul GND bersama (common cathode).
const int LED_ON = HIGH;
const int LED_OFF = LOW;
const bool TES_LED_AWAL = true;

const uint32_t INTERVAL_KIRIM_MS = 1000;
const uint32_t TIMEOUT_PERINTAH_MS = 5000;
const uint32_t DEBOUNCE_IR_US = 150000;

const int LED_PINS[] = {LED_A_RED, LED_A_YELLOW, LED_A_GREEN,
                        LED_B_RED, LED_B_YELLOW, LED_B_GREEN};
const char* NAMA_LED[] = {"MERAH A", "KUNING A", "HIJAU A",
                           "MERAH B", "KUNING B", "HIJAU B"};

volatile uint32_t count_A = 0, count_B = 0;
volatile uint32_t lastIrAMicros = 0, lastIrBMicros = 0;
portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
String faseAktif = "MERAH_KEDUA";
uint32_t lastCommandMs = 0, lastSend = 0, lastReconnect = 0, lastDiag = 0;
bool modeAman = false;
bool perluSinkron = true;
uint8_t faseLokal = 0;
uint32_t mulaiLokal = 0;
const char* FASE_LOKAL[] = {"MERAH_KEDUA", "HIJAU_A", "KUNING_A",
                             "MERAH_KEDUA", "HIJAU_B", "KUNING_B"};
const uint32_t DURASI_LOKAL[] = {2000, 10000, 3000, 2000, 10000, 3000};

void IRAM_ATTR isrIrA() {
  uint32_t now = micros();
  portENTER_CRITICAL_ISR(&mux);
  if ((uint32_t)(now - lastIrAMicros) >= DEBOUNCE_IR_US) {
    count_A++;
    lastIrAMicros = now;
  }
  portEXIT_CRITICAL_ISR(&mux);
}

void IRAM_ATTR isrIrB() {
  uint32_t now = micros();
  portENTER_CRITICAL_ISR(&mux);
  if ((uint32_t)(now - lastIrBMicros) >= DEBOUNCE_IR_US) {
    count_B++;
    lastIrBMicros = now;
  }
  portEXIT_CRITICAL_ISR(&mux);
}

void ambilCount(uint32_t &a, uint32_t &b) {
  portENTER_CRITICAL(&mux);
  a = count_A;
  b = count_B;
  portEXIT_CRITICAL(&mux);
}

void semuaLedMati() {
  for (int i = 0; i < 6; ++i) digitalWrite(LED_PINS[i], LED_OFF);
}

bool faseValid(const String &fase) {
  return fase == "MERAH_KEDUA" || fase == "HIJAU_A" ||
         fase == "KUNING_A" || fase == "HIJAU_B" || fase == "KUNING_B";
}

void setTrafficLights(const String &fase) {
  semuaLedMati();
  if (fase == "HIJAU_A") {
    digitalWrite(LED_A_GREEN, LED_ON);
    digitalWrite(LED_B_RED, LED_ON);
  } else if (fase == "KUNING_A") {
    digitalWrite(LED_A_YELLOW, LED_ON);
    digitalWrite(LED_B_RED, LED_ON);
  } else if (fase == "HIJAU_B") {
    digitalWrite(LED_B_GREEN, LED_ON);
    digitalWrite(LED_A_RED, LED_ON);
  } else if (fase == "KUNING_B") {
    digitalWrite(LED_B_YELLOW, LED_ON);
    digitalWrite(LED_A_RED, LED_ON);
  } else {
    digitalWrite(LED_A_RED, LED_ON);
    digitalWrite(LED_B_RED, LED_ON);
  }
}

void terapkanFase(const String &fase, bool paksa) {
  if (!paksa && fase == faseAktif) return;
  // Pertahankan perilaku asli: reset hitungan ruas ketika hijau baru mulai.
  bool resetA = fase != faseAktif && fase == "HIJAU_A";
  bool resetB = fase != faseAktif && fase == "HIJAU_B";
  portENTER_CRITICAL(&mux);
  if (resetA) count_A = 0;
  if (resetB) count_B = 0;
  portEXIT_CRITICAL(&mux);
  setTrafficLights(fase);
  faseAktif = fase;
  Serial.printf("[FASE %s] %s\n", modeAman ? "LOKAL" : "SERVER", fase.c_str());
}

void tesLampuAwal() {
  Serial.println("[TES] Perhatikan setiap warna dan ruas. Ini hanya perintah GPIO.");
  for (int i = 0; i < 6; ++i) {
    semuaLedMati();
    Serial.printf("[TES] %s - GPIO %d\n", NAMA_LED[i], LED_PINS[i]);
    digitalWrite(LED_PINS[i], LED_ON);
    delay(1500);
  }
  semuaLedMati();
  Serial.println("[TES] Selesai.");
}

void tampilkanDiagnostik() {
  uint32_t a, b;
  ambilCount(a, b);
  Serial.printf("[IR] A(GPIO %d)=%d count=%lu | B(GPIO %d)=%d count=%lu | WiFi=%s | %s\n",
                PIN_IR_A, digitalRead(PIN_IR_A), (unsigned long)a,
                PIN_IR_B, digitalRead(PIN_IR_B), (unsigned long)b,
                WiFi.status() == WL_CONNECTED ? "OK" : "PUTUS",
                faseAktif.c_str());
}

void jalankanModeLokal() {
  uint32_t now = millis();
  if (!modeAman && now - lastCommandMs >= TIMEOUT_PERINTAH_MS) {
    modeAman = true;
    faseLokal = 0;
    mulaiLokal = now;
    Serial.println("[LOKAL] Server tidak merespons; mulai fase waktu tetap.");
    terapkanFase("MERAH_KEDUA", true);
  }
  if (modeAman && now - mulaiLokal >= DURASI_LOKAL[faseLokal]) {
    faseLokal = (faseLokal + 1) % 6;
    mulaiLokal = now;
    terapkanFase(FASE_LOKAL[faseLokal], false);
  }
}

void kirimDanTerimaPerintah() {
  if (WiFi.status() != WL_CONNECTED) {
    if (millis() - lastReconnect >= 5000) {
      lastReconnect = millis();
      Serial.println("[WIFI] Mencoba menyambung ulang...");
      WiFi.reconnect();
    }
    return;
  }
  static bool ipSudahTampil = false;
  if (!ipSudahTampil) {
    Serial.print("[WIFI] IP ESP32: ");
    Serial.println(WiFi.localIP());
    ipSudahTampil = true;
  }

  uint32_t a, b;
  ambilCount(a, b);
  StaticJsonDocument<512> doc;
  doc["lane_a"]["count"] = a;
  doc["lane_a"]["queue"] = 0.0;  // HC-SR04 tidak dipasang.
  doc["lane_a"]["ir_raw"] = digitalRead(PIN_IR_A);
  doc["lane_b"]["count"] = b;
  doc["lane_b"]["queue"] = 0.0;
  doc["lane_b"]["ir_raw"] = digitalRead(PIN_IR_B);
  doc["fase_aktual"] = faseAktif; // Fase yang diperintahkan GPIO, bukan verifikasi cahaya.
  doc["mode_aman"] = modeAman || perluSinkron;

  String body;
  serializeJson(doc, body);
  HTTPClient http;
  http.setConnectTimeout(1200);
  http.setTimeout(1200);
  if (!http.begin(serverUrl)) {
    Serial.println("[HTTP] Gagal membuka URL");
    return;
  }
  http.addHeader("Content-Type", "application/json");
http.addHeader("X-SmartCross-Key", API_TOKEN);
  int code = http.POST(body);
  if (code == 200) {
    StaticJsonDocument<512> resp;
    DeserializationError err = deserializeJson(resp, http.getString());
    const char* p = resp["fase"] | "";
    String fase(p);
    if (!err && faseValid(fase)) {
      // Saat kembali dari mode lokal, backend baru harus memulai dengan dua merah.
      if ((modeAman || perluSinkron) && fase != "MERAH_KEDUA") {
        Serial.println("[HTTP] Menunggu perintah MERAH_KEDUA untuk sinkronisasi.");
      } else {
        bool kembali = modeAman || perluSinkron;
        modeAman = false;
        perluSinkron = false;
        lastCommandMs = millis();
        terapkanFase(fase, kembali);
        Serial.printf("[HTTP 200] A=%lu B=%lu | perintah=%s\n",
                      (unsigned long)a, (unsigned long)b, fase.c_str());
      }
    } else {
      Serial.println("[HTTP] Balasan JSON/fase tidak valid.");
    }
  } else {
    Serial.printf("[HTTP GAGAL] kode=%d, URL=%s\n", code, serverUrl.c_str());
    if (code < 0) Serial.println(http.errorToString(code));
  }
  http.end();
}

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("\n=== SMARTCROSS REVISI ===");

  pinMode(PIN_IR_A, INPUT);
  pinMode(PIN_IR_B, INPUT);
  for (int i = 0; i < 6; ++i) {
    pinMode(LED_PINS[i], OUTPUT);
    digitalWrite(LED_PINS[i], LED_OFF);
  }
  if (TES_LED_AWAL) tesLampuAwal();
  terapkanFase("MERAH_KEDUA", true);

  attachInterrupt(digitalPinToInterrupt(PIN_IR_A), isrIrA, FALLING);
  attachInterrupt(digitalPinToInterrupt(PIN_IR_B), isrIrB, FALLING);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(ssid, password);
  Serial.print("[WIFI] SSID: ");
  Serial.println(ssid);
  Serial.print("[SERVER] ");
  Serial.println(serverUrl);
  lastCommandMs = millis();
  lastReconnect = millis();
}

void loop() {
  jalankanModeLokal();
  uint32_t now = millis();
  if (now - lastDiag >= 1000) {
    lastDiag = now;
    tampilkanDiagnostik();
  }
  if (now - lastSend >= INTERVAL_KIRIM_MS) {
    lastSend = now;
    kirimDanTerimaPerintah();
  }
  jalankanModeLokal();
  delay(5);
}
