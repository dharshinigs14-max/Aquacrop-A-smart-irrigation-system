/*
  ============================================================
  AquaCrop Network — ESP32 WiFi Firmware (FINAL)
  Sends data to Flask dashboard over WiFi

  Wiring:
    HC-SR04 TRIG → GPIO 5
    HC-SR04 ECHO → GPIO 18
    Rain Sensor  → GPIO 34 (analog)
    HC-SR04 VCC  → VIN (5V)
    Rain VCC     → 3.3V
    Both GND     → GND
  ============================================================
*/

#include <WiFi.h>
#include <HTTPClient.h>

// ── WiFi credentials ─────────────────────────────────────────
const char* ssid     = "KAVERI HOSTEL";      // ← change this
const char* password = "Kaveri@C&1&T";  // ← change this

// ── Flask server ─────────────────────────────────────────────
// Replace YOUR_PC_IP with your PC's IP address
// Find it by running:  ipconfig  in Windows CMD
// Look for "IPv4 Address" e.g. 192.168.1.5
const char* serverName = "http://10.10.228.82:5000/api/sensor/dharsh.01";  // ← change IP

// ── Pins ─────────────────────────────────────────────────────
#define TRIG_PIN        5
#define ECHO_PIN        18
#define RAIN_SENSOR_PIN 34

long  duration;
float distance;

void setup() {
  Serial.begin(115200);
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);

  Serial.println("Connecting to WiFi...");
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("");
  Serial.println("WiFi Connected!");
  Serial.print("ESP32 IP: ");
  Serial.println(WiFi.localIP());
  Serial.print("Sending to: ");
  Serial.println(serverName);
}

void loop() {

  // ──────── ULTRASONIC SENSOR ──────────────────────────────
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(5);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  duration = pulseIn(ECHO_PIN, HIGH, 30000);

  if (duration == 0) {
    distance = 0;
  } else {
    distance = duration * 0.0343 / 2;
  }
  if (distance > 400) {
    distance = 0;
  }

  // ──────── RAIN SENSOR ────────────────────────────────────
  int rainValue = analogRead(RAIN_SENSOR_PIN);

  // ──────── SERIAL DEBUG ───────────────────────────────────
  Serial.print("Distance: ");    Serial.print(distance);  Serial.println(" cm");
  Serial.print("Rain Value: ");  Serial.println(rainValue);
  Serial.print("Rain Status: "); Serial.println(rainValue < 2000 ? "RAIN_DETECTED" : "NO_RAIN");

  // ──────── SEND TO FLASK ──────────────────────────────────
  if (WiFi.status() == WL_CONNECTED) {
    HTTPClient http;
    http.begin(serverName);
    http.addHeader("Content-Type", "application/json");

    // This JSON matches what backend/app.py expects
    String jsonData = "{";
    jsonData += "\"water_level\": " + String(distance) + ",";
    jsonData += "\"rain_value\": "  + String(rainValue);
    jsonData += "}";

    int httpResponseCode = http.POST(jsonData);

    if (httpResponseCode > 0) {
      Serial.print("HTTP Response: ");
      Serial.println(httpResponseCode);  // 200 = success
    } else {
      Serial.print("HTTP Error: ");
      Serial.println(httpResponseCode);  // -1 = cannot reach server
      Serial.println("Check: Is Flask running? Is PC IP correct?");
    }
    http.end();
  } else {
    Serial.println("WiFi disconnected — reconnecting...");
    WiFi.begin(ssid, password);
  }

  Serial.println("---");
  delay(5000);
}
