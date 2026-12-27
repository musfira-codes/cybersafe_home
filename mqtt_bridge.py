import paho.mqtt.client as mqtt
import requests
import json

API_URL = "http://127.0.0.1:5000/api/telemetry"
MQTT_BROKER = "broker.hivemq.com"
MQTT_TOPIC = "cybersafe/home/sensors"

def on_connect(client, userdata, flags, rc):
    print("Connected to HiveMQ! Listening for Wokwi sensor data...")
    client.subscribe(MQTT_TOPIC)

def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode())
        print("Wokwi Data Received:", data)
        requests.post(API_URL, json=data, timeout=2)
    except Exception as e:
        print("Error forwarding to Flask:", e)

client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message
client.connect(MQTT_BROKER, 1883, 60)
client.loop_forever()
