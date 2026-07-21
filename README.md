# TP Ingénierie du Web — API REST pour une Flotte d'Objets Connectés

**Master 2 – ESGI** · Yocto Project (branche *scarthgap*) · Cible : `qemux86-64`

Image Linux autonome « station météo » : broker MQTT local (Mosquitto), capteur simulé
publiant sur `esgi/m2/meteo`, API REST Flask servie par Gunicorn derrière Nginx en
reverse-proxy.

## Contenu du dépôt

- [`meta-weather-station/`](meta-weather-station/) — le layer Yocto complet (recette
  d'image, recette applicative, services systemd, bbappend Nginx).
- [`RAPPORT_TP_IW.md`](RAPPORT_TP_IW.md) — le rapport, avec le code, les configurations
  et les captures d'écran de preuve (`image1.png` à `image5.png`).

## Reproduire le build

```bash
# 1. Récupérer poky et meta-openembedded (branche scarthgap)
git clone -b scarthgap git://git.yoctoproject.org/poky
git clone -b scarthgap git://git.openembedded.org/meta-openembedded

# 2. Placer le layer dans l'arborescence
git clone <ce-depot> && cp -r tp-iw-weather-station/meta-weather-station poky/

# 3. Initialiser l'environnement
cd poky && source oe-init-build-env build

# 4. Activer les couches (chemins à adapter)
bitbake-layers add-layer ../../meta-openembedded/meta-oe \
                         ../../meta-openembedded/meta-python \
                         ../../meta-openembedded/meta-networking \
                         ../../meta-openembedded/meta-webserver \
                         ../meta-weather-station

# 5. systemd comme init manager, dans conf/local.conf
echo 'INIT_MANAGER = "systemd"' >> conf/local.conf

# 6. Compiler
bitbake weather-station-image
```

## Tester

```bash
# Démarrer QEMU (SSH: hôte 2222 → cible 22, HTTP: hôte 8080 → cible 80)
QB_SLIRP_OPT="-netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22,hostfwd=tcp:127.0.0.1:8080-:80" \
  runqemu qemux86-64 nographic slirp

# Sur la cible (ssh root@localhost -p 2222)
systemctl status mosquitto weather-sensor weather-api nginx
mosquitto_sub -t esgi/m2/meteo -v

# Depuis la machine hôte, via le reverse-proxy Nginx
curl -i http://localhost:8080/api/v1/meteo
# → {"humidity": 40.1, "temperature": 23.9}
```
