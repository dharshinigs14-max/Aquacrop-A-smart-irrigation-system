/*
  AquaCrop Network — ESP32 Firmware
  Based on your original code — same pins, same logic.
  Only change: output format updated for Python dashboard.

  Wiring (same as your setup):
    HC-SR04 TRIG → GPIO 5
    HC-SR04 ECHO → GPIO 18
    Rain Sensor  → GPIO 34 (analog)
    VCC / GND    → as before
*/

#define TRIG_PIN  5
#define ECHO_PIN  18
#define RAIN_PIN  34

// ── Set this to the distance (cm) from sensor to JUG BOTTOM when empty ──
// Open Serial Monitor, hold jug empty, read DISTANCE value → put it here
#define JUG_EMPTY_CM  20.0

void setup() {
  Serial.begin(115200);
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  // RAIN_PIN 34 is analog input — no pinMode needed
  Serial.println("AquaCrop ESP32 Ready");
}

void loop() {

  // ──────────── ULTRASONIC ────────────────────────────────────
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duration = pulseIn(ECHO_PIN, HIGH, 30000);

  float distance;
  float waterLevel;

  if (duration == 0) {
    distance   = -1;
    waterLevel = 0;
  } else {
    distance   = duration * 0.034 / 2;          // cm to water surface
    waterLevel = JUG_EMPTY_CM - distance;        // actual water level in jug
    if (waterLevel < 0) waterLevel = 0;          // clamp
    if (waterLevel > JUG_EMPTY_CM) waterLevel = JUG_EMPTY_CM;
  }

  // ──────────── RAIN SENSOR ───────────────────────────────────
  int rainValue = analogRead(RAIN_PIN);

  // Your original threshold: below 2000 = rain detected
  bool isRaining = (rainValue < 2000);

  // ──────────── SEND DATA (format Python bridge reads) ────────
  // This single line is what serial_bridge.py parses:
  Serial.print("WATER:");
  Serial.print(waterLevel, 1);
  Serial.print(",RAIN:");
  Serial.println(isRaining ? 1 : 0);

  // ──────────── DEBUG (visible in Arduino Serial Monitor) ─────
  Serial.print("  [Raw distance]  "); Serial.print(distance, 1);   Serial.println(" cm");
  Serial.print("  [Water level]   "); Serial.print(waterLevel, 1); Serial.println(" cm");
  Serial.print("  [Rain analog]   "); Serial.print(rainValue);
  Serial.print("  → ");              Serial.println(isRaining ? "RAIN_DETECTED" : "NO_RAIN");
  Serial.println("---");

  delay(2000);
}
