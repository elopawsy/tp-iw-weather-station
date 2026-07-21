SUMMARY = "Capteur météo simulé + API REST Flask/Gunicorn (services systemd)"
DESCRIPTION = "Installe sensor.py (publie sur MQTT) et api.py (API REST Flask servie \
par Gunicorn), ainsi que leurs deux unités systemd."
LICENSE = "CLOSED"

SRC_URI = " \
    file://sensor.py \
    file://api.py \
    file://weather-sensor.service \
    file://weather-api.service \
"

S = "${WORKDIR}"

# Gestion des services par systemd
inherit systemd

# Dépendances d'exécution vers les paquets Python nécessaires
RDEPENDS:${PN} += " \
    python3-core \
    python3-paho-mqtt \
    python3-flask \
    python3-gunicorn \
"

# Déclaration des deux unités systemd fournies par ce paquet
SYSTEMD_SERVICE:${PN} = "weather-sensor.service weather-api.service"
# Démarrage automatique au boot
SYSTEMD_AUTO_ENABLE = "enable"

do_install() {
    # Scripts Python dans /usr/bin
    install -d ${D}${bindir}
    install -m 0755 ${WORKDIR}/sensor.py ${D}${bindir}/sensor.py
    install -m 0755 ${WORKDIR}/api.py    ${D}${bindir}/api.py

    # Unités systemd
    install -d ${D}${systemd_system_unitdir}
    install -m 0644 ${WORKDIR}/weather-sensor.service ${D}${systemd_system_unitdir}/
    install -m 0644 ${WORKDIR}/weather-api.service    ${D}${systemd_system_unitdir}/
}

FILES:${PN} += " \
    ${bindir}/sensor.py \
    ${bindir}/api.py \
"
