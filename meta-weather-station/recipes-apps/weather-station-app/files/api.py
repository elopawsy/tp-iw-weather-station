#!/usr/bin/env python3
"""API REST météo (Flask).

S'abonne au topic MQTT esgi/m2/meteo du broker LOCAL, garde en mémoire la
dernière valeur reçue et l'expose au format JSON sur /api/v1/meteo.

En production, servie par Gunicorn : `gunicorn --bind 127.0.0.1:8000 api:app`.
Le client MQTT est démarré au niveau module (à l'import) car Gunicorn importe
`api:app` et n'exécute jamais le bloc __main__.
"""
import json
import threading

import paho.mqtt.client as mqtt
from flask import Flask, jsonify

BROKER = "localhost"
PORT = 1883
TOPIC = "esgi/m2/meteo"

app = Flask(__name__)

# Dernière valeur reçue, protégée par un verrou (accès depuis le thread MQTT
# et depuis le thread de requête Flask).
_lock = threading.Lock()
latest = {"temperature": None, "humidity": None}


def on_connect(client, userdata, flags, reason_code, properties):
    # (Re)souscription au topic à chaque connexion.
    client.subscribe(TOPIC)


def on_message(client, userdata, msg):
    global latest
    try:
        data = json.loads(msg.payload.decode())
        with _lock:
            latest = {
                "temperature": data.get("temperature"),
                "humidity": data.get("humidity"),
            }
    except (ValueError, TypeError):
        # Message mal formé : on l'ignore.
        pass


def _start_mqtt():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(BROKER, PORT, keepalive=60)
    client.loop_start()  # thread réseau MQTT en arrière-plan
    return client


# Démarré à l'import (donc aussi sous Gunicorn, dans chaque worker).
mqtt_client = _start_mqtt()


@app.route("/api/v1/meteo")
def meteo():
    with _lock:
        return jsonify(latest)


if __name__ == "__main__":
    # Serveur de développement uniquement (déconseillé en production).
    app.run(host="127.0.0.1", port=8000)
