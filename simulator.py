import time
import random
import json
import urllib.request
from datetime import datetime

# Agar aapka Flask API kisi aur endpoint par data receive karta hai to yahan update kar lein
API_URL = "http://127.0.0.1:5000/api/sensor-data"
INTERVAL_SECONDS = 3

def generate_sensor_data():
    """Realistic smart home sensor reading generate karta hai."""
    is_anomaly = random.random() < 0.15  # 15% chance of alert/anomaly

    if is_anomaly:
        data = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "temperature": round(random.uniform(38.0, 52.0), 2),  # High temp alert
            "humidity": round(random.uniform(15.0, 30.0), 2),
            "gas_level": random.randint(450, 800),               # Gas leak alert
            "motion_detected": True,
            "door_status": random.choice(["OPEN", "FORCED"]),
            "status": "ALERT"
        }
    else:
        data = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "temperature": round(random.uniform(21.0, 29.0), 2),
            "humidity": round(random.uniform(40.0, 65.0), 2),
            "gas_level": random.randint(50, 180),
            "motion_detected": random.choice([False, False, True]),
            "door_status": "LOCKED",
            "status": "NORMAL"
        }
    return data

def send_to_flask(data):
    """Data ko Flask server par POST karta hai (agar endpoint ready ho)."""
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=2) as response:
            print(f"[SENT {response.status}] {data}")
    except Exception:
        # Agar Flask server band ho ya endpoint naam alag ho to console par print karega
        print(f"[LOCAL SIM] {data}")

def main():
    print("========================================")
    print("  Cyber Safe Home - Sensor Simulator")
    print("  Press Ctrl + C to stop")
    print("========================================\n")
    try:
        while True:
            reading = generate_sensor_data()
            send_to_flask(reading)
            time.sleep(INTERVAL_SECONDS)
    except KeyboardInterrupt:
        print("\nSimulator stopped.")

if __name__ == "__main__":
    main()
