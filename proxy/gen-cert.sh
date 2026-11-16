#!/bin/sh
# Erzeugt einmalig ein selbstsigniertes Zertifikat für https://localhost:8443
# (docker-compose-Service "certgen"). HAProxy erwartet Zertifikat + Schlüssel
# in einer PEM-Datei.
set -e
CERT=/certs/localhost.pem
if [ -f "$CERT" ]; then
    echo "Zertifikat vorhanden: $CERT"
    exit 0
fi
apk add --no-cache openssl >/dev/null
openssl req -x509 -newkey rsa:2048 -nodes -days 825 \
    -subj "/CN=localhost" \
    -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" \
    -keyout /tmp/key.pem -out /tmp/cert.pem
cat /tmp/cert.pem /tmp/key.pem > "$CERT"
echo "Zertifikat erzeugt: $CERT"
