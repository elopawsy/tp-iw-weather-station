# Fournit un nginx.conf personnalisé (reverse-proxy vers Gunicorn).
# Le recipe de base nginx liste déjà "file://nginx.conf" dans SRC_URI et
# l'installe dans ${sysconfdir}/nginx/nginx.conf ; en préfixant FILESEXTRAPATHS
# avec notre dossier files/, BitBake résout ce nom vers NOTRE fichier.
FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
