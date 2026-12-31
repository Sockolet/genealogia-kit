#!/usr/bin/env bash
# Instala dependencias y compila todos los servidores MCP del kit.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "==> Instalando y compilando familysearch-mcp..."
(cd "$ROOT/mcp/familysearch-mcp" && npm install && npm run build)

for srv in galiciana-mcp prensahistorica-mcp lavoz-mcp; do
  echo "==> Instalando $srv..."
  (cd "$ROOT/mcp/$srv" && npm install)
done

chmod +x "$ROOT/scripts/lanzar_navegador_auth.sh" \
         "$ROOT/scripts/exportar_gedcom.py" \
         "$ROOT/scripts/generar_arbol_directo.py" \
         "$ROOT/scripts/generar_arbol_extenso.py" \
         "$ROOT/scripts/generar_solicitudes_rc.py" \
         "$ROOT/scripts/rellenar_solicitud_rc.mjs"

echo ""
echo "Instalación completada. Copia mcp.example.json a la configuración MCP de tu agente."
