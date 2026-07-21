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
