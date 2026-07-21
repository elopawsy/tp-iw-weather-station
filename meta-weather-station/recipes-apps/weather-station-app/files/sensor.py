#!/usr/bin/env python3
"""Capteur météo simulé.

Génère des valeurs de température et d'humidité aléatoires et les publie
toutes les 10 secondes sur le topic MQTT esgi/m2/meteo du broker LOCAL
(Mosquitto écoutant sur localhost:1883).
"""
import json
import random
import time

import paho.mqtt.client as mqtt

BROKER = "localhost"
PORT = 1883
TOPIC = "esgi/m2/meteo"
INTERVAL = 10  # secondes


def main():
    # paho-mqtt 2.x : la version de l'API de callbacks doit être précisée.
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.connect(BROKER, PORT, keepalive=60)
    client.loop_start()

    try:
        while True:
            payload = {
                "temperature": round(random.uniform(15.0, 30.0), 1),
                "humidity": round(random.uniform(30.0, 70.0), 1),
            }
            client.publish(TOPIC, json.dumps(payload))
            print(f"[sensor] publié sur {TOPIC}: {payload}", flush=True)
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
