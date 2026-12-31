#!/usr/bin/env bash
# Lanza una única ventana aislada de Chromium/Brave con CDP en 127.0.0.1:9223
# para autenticar en una sola sesión FamilySearch, La Voz de Galicia y Sede MJusticia.
set -euo pipefail

PORT="${CDP_PORT:-9223}"
PROFILE_DIR="${BROWSER_PROFILE_DIR:-/tmp/genealogia-browser-auth}"

BROWSER=""
for bin in chromium chromium-browser brave brave-browser google-chrome; do
  if command -v "$bin" >/dev/null 2>&1; then
    BROWSER="$bin"
    break
  fi
done

if [ -z "$BROWSER" ]; then
  echo "Error: no se encontró Chromium, Brave ni Google Chrome en PATH." >&2
  exit 1
fi

echo "Lanzando $BROWSER en 127.0.0.1:$PORT (perfil: $PROFILE_DIR)..."
exec "$BROWSER" \
  --user-data-dir="$PROFILE_DIR" \
  --remote-debugging-address=127.0.0.1 \
  --remote-debugging-port="$PORT" \
  --no-first-run \
  --no-default-browser-check \
  --new-window \
  'https://www.familysearch.org/' \
  'https://quiosco.lavozdegalicia.es/' \
  'https://sede.mjusticia.gob.es/es/tramites/certificado-nacimiento'
