# AGENTS.md — Genealogia Kit

Guía operativa para agentes de IA que asisten en una investigación genealógica rigurosa (orientada principalmente a **España y Galicia**, con soporte para fuentes internacionales y diáspora americana).

> **Skill principal:** lee y aplica `.agents/skills/investigacion-genealogica/SKILL.md` (y sus guías en `references/`) siempre que el usuario quiera comenzar o continuar su investigación genealógica.

---

## 1. Inicio de sesión rápido

- **Si aún no existe `datos/arbol.json`:** inicia la **Fase 0** de `.agents/skills/investigacion-genealogica/SKILL.md` (entrevista breve para recoger los datos familiares conocidos, localidades, accesos disponibles y objetivo inicial; crea `datos/arbol.json`, `tramites-pendientes.md` y `solicitudes-rc/registro-enviadas.md`).
- **Si ya existe `datos/arbol.json`:** lee primero `tramites-pendientes.md`, `solicitudes-rc/registro-enviadas.md`, `datos/arbol.json` y el dossier `investigacion-*.md` de la rama activa.

---

## 2. Estructura del repositorio

| Ruta | Propósito |
| --- | --- |
| `datos/arbol.json` | Fuente única de verdad del árbol familiar (privado, ignorado por Git; ver `datos/arbol.example.json`) |
| `evidencias/registro-civil/` | Certificaciones literales del Registro Civil (`YYYY-MM-DD-municipio-tipo-nombre-apellidos.pdf` y `.txt`) |
| `evidencias/parroquial/` | Partidas sacramentales (AHDS y otros archivos diocesanos) |
| `evidencias/familysearch/` | Imágenes originales descargadas de FamilySearch (`<DGS>_<imagen>.jpg`) |
| `evidencias/hemeroteca-galiciana/` | Originales JPG + `.source.json` de Galiciana |
| `evidencias/hemeroteca-prensahistorica/` | Originales JPG + `.source.json` de Prensa Histórica (MCU España) |
| `evidencias/hemeroteca-lavoz/` | Páginas PDF + `.source.json` de *La Voz de Galicia* |
| `evidencias/hemeroteca-oldnews/` | Prensa localizada vía OldNews y descargada de fuente pública |
| `evidencias/archivo-municipal/` | Padrones y documentos municipales |
| `solicitudes-rc/` | Escritos PDF fusionados con DNI + `registro-enviadas.md` |
| `salida/` | GEDCOM y árboles generados (SVG, HTML, PDF) |
| `mcp/familysearch-mcp/` | Servidor MCP para FamilySearch (Node.js / TypeScript) |
| `mcp/galiciana-mcp/` | Servidor MCP para Galiciana (Biblioteca Dixital de Galicia) |
| `mcp/prensahistorica-mcp/` | Servidor MCP para Prensa Histórica (MCU España) |
| `mcp/lavoz-mcp/` | Servidor MCP para *La Voz de Galicia* (1882–presente) |
| `scripts/` | Exportador GEDCOM, generadores de árboles y automatización del Registro Civil |
| `.agents/skills/` | Skills reutilizables (`investigacion-genealogica` y `lavoz-hemeroteca`) |

---

## 3. Reglas obligatorias de rigor documental

1. **Conservar siempre la evidencia primaria:** descarga el PDF o imagen original en `evidencias/<fuente>/` con su `.source.json`. Nunca te conformes con el OCR ni con índices sin imagen.
2. **Separación estricta de certeza:** etiqueta siempre como `[Documentado]`, `[Documentado en prensa]` o `[Hipótesis pendiente de confirmación]`. Nunca enlaces una hipótesis sin prueba primaria en `datos/arbol.json` como filiación confirmada.
3. **Homónimos:** exige al menos dos anclas independientes (cónyuge, padres, edad, domicilio, parroquia, oficio) antes de asignar un registro.
4. **Navaja de Ockham ante conflictos documentales:** distingue entre el **hecho directo del acta** y un **dato indirecto o de oídas** (declarado de memoria sobre terceros ya fallecidos). Si un único dato indirecto contradice un conjunto convergente de pruebas independientes y no tiene respaldo archivístico propio, conserva la lectura literal del acta, prioriza la explicación más sencilla (error de memoria o del escribiente) y mantén el cierre documental pendiente hasta localizar el acta directa.
5. **Sesiones de navegador autenticadas:** no cierres el navegador ni borres su perfil temporal sin confirmación explícita del usuario. **Nunca resuelvas ni evadas CAPTCHAs ni Cloudflare Turnstile:** detente y pide al usuario que los complete en la ventana visible.

---

## 4. Servidores MCP y protocolo de barrido

Los 4 servidores MCP incluidos se configuran según `mcp.example.json`:
- **`familysearch`:** `node mcp/familysearch-mcp/build/index.js` (requiere cuenta gratuita FamilySearch).
- **`galiciana`:** `node mcp/galiciana-mcp/src/index.mjs` (público, sin login; prensa gallega y BOP A Coruña).
- **`prensahistorica`:** `node mcp/prensahistorica-mcp/src/index.mjs` (público, sin login; prensa y boletines de toda España).
- **`lavoz-hemeroteca`:** `node mcp/lavoz-mcp/src/index.mjs` (búsqueda abierta; descarga PDF requiere suscripción).

Para autenticación única (Google IdP / Cl@ve) lanza `bash scripts/lanzar_navegador_auth.sh`.
Para ramas bloqueadas, sigue el protocolo de barrido profundo en `.agents/skills/investigacion-genealogica/references/barrido-profundo.md` y las fuentes complementarias en `.agents/skills/investigacion-genealogica/references/fuentes-adicionales.md`.

**Precauciones críticas de red:**
- **`sede.dacoruna.gal` (BOP A Coruña):** prohibido hacer ráfagas o peticiones paralelas (provoca bloqueo de IP). Prefiere siempre `galiciana-mcp` para buscar.
- **FamilySearch `fulltext`:** respeta pausas `>= 3 s` y detente inmediatamente ante `HTTP 429`.
- **Geneanet:** solo navegador CDP con pausas aleatorias de `6–8 s`, sin scraping agresivo ni evasión de Cloudflare.

---

## 5. Flujo de árboles, GEDCOM y calidad

Tras cualquier cambio en `datos/arbol.json`, regenera y valida todo el conjunto:
```bash
python3 scripts/exportar_gedcom.py && \
python3 scripts/generar_arbol_directo.py --max-gen 5 --out-prefix salida/arbol-directo-compacto && \
python3 scripts/generar_arbol_directo.py --out-prefix salida/arbol-directo-completo && \
python3 scripts/generar_arbol_extenso.py --out-prefix salida/arbol-extenso
```

Para publicar en Geneanet u otras plataformas externas, usa siempre `--public` (anonimiza personas vivas y elimina rutas locales/DNI):
```bash
python3 scripts/exportar_gedcom.py --public --output salida/arbol-publico.ged
```

Reglas de validación obligatorias:
- **1 sola componente conexa** (0 islas huérfanas).
- **0 familias sin padres** y **0 individuos con `SEX U`**.
- **Segundas nupcias ordenadas cronológicamente** (`FAMS`).
- **Cero rutas locales, nombres de archivos privados ni DNI** en notas exportadas.

---

## 6. Trámites en el Registro Civil de España (Sede Electrónica MJusticia)

Consulta `.agents/skills/investigacion-genealogica/references/registro-civil-es.md`. Resumen rápido:
1. Mantén los datos del solicitante y las peticiones en `solicitudes-rc.json` (ignorado por Git).
2. Genera escritos PDF + DNI: `python3 scripts/generar_solicitudes_rc.py`.
3. Lanza Chromium CDP (`bash scripts/lanzar_navegador_auth.sh`) y pide al usuario que inicie sesión con Cl@ve.
4. Ejecuta `node scripts/rellenar_solicitud_rc.mjs fill <id> [--submit]` (o `batch`).
5. Registra el resguardo inmediatamente en `solicitudes-rc/registro-enviadas.md` y actualiza `tramites-pendientes.md`.
