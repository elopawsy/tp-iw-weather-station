# Rapport TP — API REST pour une Flotte d'Objets Connectés

**Master 2 – ESGI** · Yocto (branche *scarthgap*) · Cible : `qemux86-64`

## 1. Objectif

Construire une image Linux autonome « station météo » embarquant son propre broker MQTT
(Mosquitto) et deux services gérés par systemd :

- `sensor.py` : publie température/humidité aléatoires toutes les 10 s sur le topic MQTT `esgi/m2/meteo`.
- `api.py` (Flask) : s'abonne au topic, garde la dernière valeur et l'expose sur `/api/v1/meteo`.

L'API est servie par **Gunicorn** (`127.0.0.1:8000`), derrière **Nginx** en reverse-proxy (port 80).

```
curl (hôte :8080) → Nginx :80 → Gunicorn :8000 → Flask ← MQTT (Mosquitto :1883) ← sensor.py
```

---

## 2. Étape 1 — Environnement et layers

Layer créé avec `bitbake-layers create-layer meta-weather-station`, puis couches activées
dans `build/conf/bblayers.conf` : `meta-oe`, `meta-python`, `meta-networking` (+ `meta-webserver`,
nécessaire pour nginx) et `meta-weather-station`.

systemd activé dans `build/conf/local.conf` (et **pas** dans la recette d'image) :

```
INIT_MANAGER = "systemd"
```

Couches activées (`bitbake-layers show-layers`) :

![Capture 1 — bitbake-layers show-layers](image1.png)

---

## 3. Étape 2 — Recette d'image : `weather-station-image.bb`

```bitbake
SUMMARY = "Image station météo : broker MQTT local + API Flask/Gunicorn derrière Nginx"
LICENSE = "MIT"

# Réutilise core-image-minimal via require (et NON inherit, réservé aux classes)
require recipes-core/images/core-image-minimal.bb

# Serveur SSH (absent de core-image-minimal) pour se connecter à la cible
IMAGE_FEATURES += "ssh-server-openssh"

# Stack technologique + application de la station météo
IMAGE_INSTALL:append = " mosquitto mosquitto-clients nginx \
    python3 python3-flask python3-paho-mqtt python3-gunicorn \
    weather-station-app"
```

---

## 4. Étape 3 — Scripts Python

### 4.1 `sensor.py` (le capteur)

> Note : `python3-paho-mqtt` de meta-python est en version 2.x → il faut passer
> `mqtt.CallbackAPIVersion.VERSION2` au constructeur du client.

```python
#!/usr/bin/env python3
import json
import random
import time

import paho.mqtt.client as mqtt

BROKER = "localhost"
PORT = 1883
TOPIC = "esgi/m2/meteo"
INTERVAL = 10  # secondes


def main():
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
```

### 4.2 `api.py` (l'API REST)

> Note : Gunicorn **importe** `api:app`, le bloc `__main__` n'est jamais exécuté →
> le client MQTT est démarré au niveau module pour que chaque worker soit abonné au topic.

```python
#!/usr/bin/env python3
import json
import threading

import paho.mqtt.client as mqtt
from flask import Flask, jsonify

BROKER = "localhost"
PORT = 1883
TOPIC = "esgi/m2/meteo"

app = Flask(__name__)

_lock = threading.Lock()
latest = {"temperature": None, "humidity": None}


def on_connect(client, userdata, flags, reason_code, properties):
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
        pass


def _start_mqtt():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(BROKER, PORT, keepalive=60)
    client.loop_start()
    return client


mqtt_client = _start_mqtt()


@app.route("/api/v1/meteo")
def meteo():
    with _lock:
        return jsonify(latest)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000)
```

---

## 5. Étape 4 — Recette applicative et services

### 5.1 `weather-station-app_1.0.bb`

```bitbake
SUMMARY = "Capteur météo simulé + API REST Flask/Gunicorn (services systemd)"
LICENSE = "CLOSED"

SRC_URI = " \
    file://sensor.py \
    file://api.py \
    file://weather-sensor.service \
    file://weather-api.service \
"

S = "${WORKDIR}"

inherit systemd

RDEPENDS:${PN} += " \
    python3-core \
    python3-paho-mqtt \
    python3-flask \
    python3-gunicorn \
"

SYSTEMD_SERVICE:${PN} = "weather-sensor.service weather-api.service"
SYSTEMD_AUTO_ENABLE = "enable"

do_install() {
    install -d ${D}${bindir}
    install -m 0755 ${WORKDIR}/sensor.py ${D}${bindir}/sensor.py
    install -m 0755 ${WORKDIR}/api.py    ${D}${bindir}/api.py

    install -d ${D}${systemd_system_unitdir}
    install -m 0644 ${WORKDIR}/weather-sensor.service ${D}${systemd_system_unitdir}/
    install -m 0644 ${WORKDIR}/weather-api.service    ${D}${systemd_system_unitdir}/
}

FILES:${PN} += " \
    ${bindir}/sensor.py \
    ${bindir}/api.py \
"
```

### 5.2 `weather-sensor.service`

```ini
[Unit]
Description=Weather sensor MQTT publisher
After=mosquitto.service network.target
Requires=mosquitto.service

[Service]
Type=simple
ExecStart=/usr/bin/python3 /usr/bin/sensor.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

### 5.3 `weather-api.service`

```ini
[Unit]
Description=Weather REST API (Gunicorn)
After=mosquitto.service network.target
Requires=mosquitto.service

[Service]
Type=simple
WorkingDirectory=/usr/bin
ExecStart=/usr/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 api:app
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

### 5.4 Nginx en reverse-proxy

`nginx_%.bbappend` — fournit notre `nginx.conf` à la place de celui du recipe de base :

```bitbake
FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
```

`nginx.conf` (partie serveur — tout le port 80 est redirigé vers Gunicorn) :

```nginx
user www;
worker_processes 1;
pid /run/nginx/nginx.pid;

events {
    worker_connections 768;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    sendfile on;
    keepalive_timeout 65;

    access_log /var/log/nginx/access.log;
    error_log  /var/log/nginx/error.log;

    server {
        listen 80 default_server;
        listen [::]:80 default_server;
        server_name _;

        location / {
            proxy_pass http://127.0.0.1:8000;
            proxy_set_header Host              $host;
            proxy_set_header X-Real-IP         $remote_addr;
            proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
```

---

## 6. Étape 5 — Compilation et tests

### 6.1 Compilation

```bash
source oe-init-build-env build-tp0
bitbake weather-station-image
```

![Capture 2 — build réussi, Tasks Summary all succeeded](image2.png)

### 6.2 Lancement QEMU

`slirp` active le réseau utilisateur (pas besoin de root) et forwarde déjà le SSH
(hôte `2222` → cible `22`). On ajoute le forward de Nginx (hôte `8080` → cible `80`)
en surchargeant `QB_SLIRP_OPT` — runqemu lit cette variable depuis l'environnement
quand l'image ne la définit pas :

```bash
QB_SLIRP_OPT="-netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22,hostfwd=tcp:127.0.0.1:8080-:80" \
  runqemu qemux86-64 nographic slirp
```

> ⚠️ `slirp,hostfwd=…` collé en un seul mot n'est **pas** valide (runqemu répond
> « Can't handle unknown args ») : `slirp` est un argument à part, et le
> port-forwarding passe par `QB_SLIRP_OPT`, pas par un argument runqemu.

### 6.3 Vérifications

**Sur la cible** (`ssh root@localhost -p 2222`) — les 4 services sont actifs :

```bash
systemctl status mosquitto weather-sensor weather-api nginx
```

![Capture 3 — services systemd active (running)](image3.png)

**Sur la cible** — le capteur publie bien sur le broker local :

```bash
mosquitto_sub -t esgi/m2/meteo -v
```

![Capture 4 — messages MQTT reçus par mosquitto_sub](image4.png)

**Depuis la machine hôte** — l'API répond à travers le reverse-proxy :

```bash
curl -i http://localhost:8080/api/v1/meteo
```

![Capture 5 — curl via le reverse-proxy Nginx](image5.png)

L'en-tête `Server: nginx/1.24.0` prouve le passage par le reverse-proxy, et le corps JSON
`{"humidity": 40.1, "temperature": 23.9}` prouve que toute la chaîne
MQTT → Flask → Gunicorn → Nginx fonctionne.

---

## 7. Difficultés rencontrées

- **paho-mqtt 2.x** : `mqtt.CallbackAPIVersion.VERSION2` obligatoire à la création du client.
- **Gunicorn** n'exécute pas le `__main__` → connexion MQTT initialisée au niveau module dans `api.py`.
- **nginx** n'est pas dans meta-openembedded « de base » : il a fallu ajouter la couche `meta-webserver` à `bblayers.conf`.
