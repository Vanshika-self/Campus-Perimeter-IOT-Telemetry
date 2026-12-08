const int PIR_PIN = 13;

void setup() {
  Serial.begin(115200);
  pinMode(PIR_PIN, INPUT);
}

void loop() {
  int motion = digitalRead(PIR_PIN);
  Serial.print("{\"zone_id\":\"ZONE-A-MAIN-GATE\",\"motion_detected\":");
  Serial.print(motion ? "true" : "false");
  Serial.println(",\"battery_pct\":87,\"signal_dbm\":-65}");
  delay(2000);
}