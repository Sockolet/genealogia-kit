---
name: lavoz-hemeroteca
description: Search the historical archive of La Voz de Galicia (quiosco.lavozdegalicia.es, 1882-present) and download authenticated original page PDFs using the user's subscriber session via lavoz-mcp.
---

# Hemeroteca de La Voz de Galicia (`lavoz-mcp`)

Usa este flujo para buscar esquelas, anuncios matrimoniales, nacimientos y noticias históricas en `quiosco.lavozdegalicia.es` y descargar las páginas PDF originales con la suscripción del usuario.

## 1. Herramientas disponibles

Si el servidor MCP `lavoz-hemeroteca` está cargado en la sesión, usa sus herramientas:
- `search-hemeroteca`: busca por texto y rango de fechas (`YYYY-MM-DD`); devuelve `totalHits`, fecha, edición, página (`folio`), nombre de fichero (`pageFile`, ej. `G11P2.EPS`) y extracto OCR. **Funciona incluso sin iniciar sesión.**
- `check-session`: comprueba si la sesión de suscriptor guardada en `~/.lavoz-mcp/config.json` sigue activa.
- `login-with-browser` (o `npm --prefix mcp/lavoz-mcp run login`): abre Brave/Chromium en perfil aislado para que el usuario inicie sesión manualmente con su cuenta de suscriptor y guarda solo las cookies en `~/.lavoz-mcp/config.json` (`0600`).
- `download-page-pdf`: descarga el PDF original autenticado y crea junto a él un archivo `.source.json` de trazabilidad.

También puedes usar directamente el CLI equivalente desde la raíz del repositorio:
```bash
node mcp/lavoz-mcp/src/cli.mjs search '"García López"' --from 1882-01-04 --to 2025-12-31 --pages 3
node mcp/lavoz-mcp/src/cli.mjs status
node mcp/lavoz-mcp/src/cli.mjs login
node mcp/lavoz-mcp/src/cli.mjs download YYYY-MM-DD GxxPyy.EPS evidencias/hemeroteca-lavoz/YYYY-MM-DD-edicion-pNN-slug.pdf
```

## 2. Reglas de uso y rigor genealógico

1. **No descargar PDFs a ciegas:** la suscripción tiene límite mensual de descargas (HTTP `409`). Filtra primero leyendo los extractos OCR con `search-hemeroteca` y descarga únicamente las páginas con coincidencia familiar alta.
2. **OCR ≠ lectura visual:** nunca tomes un extracto OCR como hecho definitivo; tras descargar el PDF, verifica el texto con `pdftotext -layout` y lee visualmente la imagen real de la página.
3. **Variantes de búsqueda y apellidos partidos por salto de línea:** prueba con tildes y sin tildes, con comillas exactas (`"Nombre Apellido"`) y sin comillas junto a la localidad, ya que el OCR histórico suele deformar letras. Además, en columnas estrechas un apellido puede quedar truncado por un cambio de línea (p. ej. `Fer-` / `nández` o `Ro-` / `dríguez`): si una búsqueda por nombre completo falla, prueba omitiendo uno de los apellidos, combinando calle/parroquia + nombre, o filtrando por el rango exacto de fechas.
4. **Convención de guardado:** guarda los originales en `evidencias/hemeroteca-lavoz/` con el patrón `AAAA-MM-DD-edicion-pNN-descripcion.pdf`.
5. **Seguridad:** nunca pidas ni guardes la contraseña del usuario en chat o en archivos del proyecto; solo se guardan cookies temporales de sesión en `~/.lavoz-mcp/config.json`.
