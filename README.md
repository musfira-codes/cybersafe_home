# Cyber Safe Smart Home with IoT

A 100% software-based, virtual Smart Home IoT security system built with **Python Flask**, **SQLite**, **Chart.js**, **MQTT (HiveMQ)**, and **Wokwi ESP32 Simulation**.

## Features
- **Authentication & Security:** bcrypt password hashing, Role-Based Access Control (Admin vs. Family Member), SQL Injection protection (parameterized queries), and 3-attempt Brute Force lockout (5 minutes).
- **IoT Simulation & Two-Way Control:** Live ESP32 telemetry (DHT22 Temp, Gas/Smoke, PIR Motion, Door Sensor) via MQTT (`broker.hivemq.com`) and remote dashboard-to-Wokwi LED control.
- **Smart Alerts:** Extreme temperature alerts (`<= 5°C` or `>= 45°C`), high gas/smoke alerts (`> 400 ppm`), door breach & motion intrusion alarms in `AWAY`/`NIGHT` modes, and Emergency SOS.
- **Smart Lock PIN:** 4-digit PIN verification (`1234`) for unlocking the door, with failed attempt logging.
- **Live Webcam & Charts:** Real-time Chart.js graphs and browser-based webcam feed triggered by motion or manual toggle.
- **Attack Simulation:** Admin-only SQLi and Brute Force simulation buttons for viva demonstrations.

## How to Run
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
