# Protocolo de barrido profundo (6 frentes + detalles técnicos)

Consulta esta referencia cada vez que una rama se bloquee o una búsqueda literal no devuelva coincidencias.

---

## 0. Regla crítica en prensa histórica: palabras partidas por salto de línea

En periódicos y boletines impresos a varias columnas estrechas (esquelas, listas de reemplazo, censos electorales, movimiento de población), **es muy habitual que un nombre o, sobre todo, un apellido quede partido con guión al final de línea** (p. ej. `Fer-` + salto de línea + `nández`, `Ro-` + salto de línea + `dríguez`, `Mar-` + salto de línea + `tínez`). El OCR suele indexarlo como dos fragmentos separados (con o sin guión), provocando **falsos negativos** al buscar el apellido completo o entrecomillado.

**Cómo evitar perder registros por partición de línea (en Galiciana, Prensa Histórica MCU, *La Voz*, BOP y OldNews):**
1. **No confíes en una sola consulta con los dos apellidos juntos:** lanza siempre búsquedas alternativas dejando fuera uno de los apellidos cada vez (`"Nombre" + Apellido1` y `"Nombre" + Apellido2`, o `Apellido2 + Municipio/Calle`).
2. **Usa anclas no nominales:** busca por **calle/domicilio**, **parroquia/aldea**, **cónyuge** o **fecha exacta** (p. ej. `list-issues-by-date` en Galiciana/MCU en los 2–5 días posteriores a una defunción o boda) y revisa visualmente la sección de esquelas o Registro Civil.
3. **Fragmentos y comodines:** en apellidos largos o poco frecuentes, prueba búsquedas con comodín si el motor lo admite (p. ej. `Fernan*` / `*nandez`) o los fragmentos silábicos más largos cuando sospeches un corte en una columna estrecha.

---

## 1. FamilySearch (`familysearch-mcp` y API CDP)

- **Herramientas MCP:** `search-records`, `search-persons`, `search-fulltext`, `search-catalog`, `get-person`, `get-ancestors`, `get-descendants`, `get-sources`, `get-film-images`, `view-image`, `download-image`.
- **Verifica siempre la cobertura real del catálogo (`search-catalog`)** antes de asumir que un registro «no existe»: muchos ayuntamientos o parroquias tienen vacíos temporales en los microfilmes digitalizados (p. ej. cortes a mediados del s. XIX o ausencia de padrones municipales).
- **Variantes obligatorias:**
  - Transliteraciones y grafías históricas: `x/j/g`, `y/i`, `b/v`, `z/c/s`, `ll/y`, nombres compuestos invertidos o abreviados (`M.ª`, `Jph.`, `Fco.`).
  - Búsqueda **sin apellido del inscrito** filtrando solo por nombre + padres, o solo por cónyuge + parroquia + horquilla de años.
  - Rastreo de **hermanos, gemelos, padres viudos y domicilios calle por calle** en padrones municipales.
- **Detalles técnicos si consultas endpoints vía CDP en navegador:**
  1. Incluir la cabecera `Authorization: Bearer <fssessionid>` (la cookie sola devuelve `HTTP 401` en `/platform/*` y `/service/search/*`).
  2. Añadir siempre `m.queryRequireDefault=on` (y `q.surname.exact=on` si quieres exactitud) en `/service/search/hr/v2/personas`, `/service/search/tree/v2/personas` y `/service/search/catalog/v3/search`; sin ese parámetro la API ignora filtros.
  3. `/service/search/fulltext/search` aplica `HTTP 429` con rapidez: espaciar peticiones `>= 3 s` (el MCP ya lo aplica) y detenerse de inmediato si aparece `429`.

---

## 2. Prensa Histórica de España — MCU (`prensahistorica-mcp`)

- Cubre prensa histórica y boletines provinciales de **toda España** en acceso abierto (`prensahistorica.mcu.es`), sin necesidad de cuenta.
- **Flujo recomendado:**
  1. `search-ocr` con frases entrecomilladas (`"Apellido1 Apellido2"`), variantes sin tilde y acotación `yearFrom`/`yearTo`.
  2. Si ya conoces una fecha exacta (por esquela, defunción o reemplazo), usa `list-issues-by-date`.
  3. Enumera páginas con `get-issue-pages` y descarga el JPG de resolución completa con `download-page-image` en `evidencias/hemeroteca-prensahistorica/`.
- Lee siempre la imagen descargada visualmente: el OCR suele confundir dígitos y letras en columnas estrechas.

---

## 3. Galiciana (`galiciana-mcp`) — Prensa gallega y BOP A Coruña

- Cubre prensa histórica gallega (*El Ideal Gallego*, *El Noroeste*, *El Orzán*, *El Compostelano*, *Vida Gallega*, *El Eco de Galicia*, etc.) y el **BOP de A Coruña** en acceso abierto (`biblioteca.galiciana.gal`).
- **Flujo recomendado:** `search-ocr` (opcionalmente `onlyNewspapers: true`) → `get-issue-pages` → `download-page-image` en `evidencias/hemeroteca-galiciana/`.
- **Importante si navegas en web:** la ruta correcta del visor es `/gl/catalogo_imagenes/grupo.do?path=<id>` (no `/gl/publicaciones/grupo.do`).

---

## 4. La Voz de Galicia (`lavoz-mcp`, 1882–presente)

- `search-hemeroteca` funciona incluso sin suscripción; `download-page-pdf` requiere sesión de suscriptor activa y tiene límite mensual (`HTTP 409`). **Filtra siempre leyendo el extracto OCR antes de descargar el PDF.**
- Busca tanto nombres completos como **parejas de apellidos**, **direcciones/calles** (`"Nombre calle" + Apellido`), colaterales en esquelas y secciones de **`Movimiento de población` / `Registro Civil`** (*Nacimientos, Matrimonios, Defunciones* por distrito).
- **Fallback CDP si `lavoz-mcp` recibe HTTP 403 fuera del navegador:** consultar dentro de una pestaña autenticada en `historico.htm` con:
  `fetch('/historico/buscar?fechaInicio=DD-MM-YYYY&fechaFin=DD-MM-YYYY&texto=...&inicio=1&orden=0')`
  (`inicio` es 1-based, 6 resultados por página; claves JSON: `totalHits` y `content[].field[]` con `summary`, `EDICION`, `SECCION`, `FANO`, `FMES`, `FDIA`, `FOLIO`, `NOMBREFICHERO`).
- Comprueba el texto de los PDFs descargados con `pdftotext -layout` y verifica visualmente edades/fechas sospechosas.

---

## 5. Boletines Oficiales Provinciales (BOP)

- **Qué buscar primero en el BOP (altísimo valor genealógico):**
  - **Quintas / reemplazos / prófugos municipales** (19–21 años tras el nacimiento): suelen incluir **padre, madre y parroquia**.
  - **Comandancia de Marina / inscripción marítima** (frecuentemente octubre–noviembre): incluyen **padre, madre, parroquia y fecha exacta de nacimiento**.
  - **Censos electorales y listas de jurados:** aportan edad, profesión, calle y vecinos del mismo hogar.
  - **Expropiaciones, subastas, herencias y edictos judiciales.**
- **PRECAUCIÓN CRÍTICA con `sede.dacoruna.gal` (BOP A Coruña):**
  - **Prohibido lanzar peticiones en ráfaga o en paralelo:** la sede bloquea la IP con facilidad.
  - Prefiere **siempre `galiciana-mcp`** para buscar e indexar el BOP de A Coruña.
  - Usa `sede.dacoruna.gal/subtel/archivo/descargarbopanteriores/YYYY/MM/DD` solo de forma puntual, secuencial y con pausas amplias. Si aparece cualquier corte TLS o bloqueo, detente de inmediato y vuelve a Galiciana.

---

## 6. OldNews y Geneanet (navegador CDP prudente)

### OldNews (`oldnews.com`)
- Útil para aprovechar su OCR de prensa histórica sin iniciar sesión (`https://www.oldnews.com/en/search?qkeyword=Apellido1+Apellido2`), anotar cabecera, fecha y página, y **descargar el original desde Galiciana, Prensa Histórica MCU o el BOP correspondiente**.
- **Notas técnicas:** navega la pestaña y espera `>= 6 s` para que React renderice; **no** combines comillas con `+matchExactly=true` dentro de `qkeyword` (devuelve cero resultados).

### Geneanet (`geneanet.org`)
- **No uses scrapers agresivos ni MCPs automatizados contra Geneanet:** aplica protección Cloudflare y limita cuentas ante ráfagas.
- **Protocolo seguro por navegador (CDP):**
  - Espacia cada petición con pausas aleatorias de **6–8 segundos**.
  - Excluye tu propio usuario en búsquedas globales.
  - En árboles locales de referencia que cubran la misma parroquia, revisa el **índice alfabético completo** (`m=N&v=<apellido>&o=i`) de todos los apellidos de la rama (también los frecuentes y sus variantes).
  - Si aparece una verificación de Cloudflare/CAPTCHA, **detente y pide al usuario que la resuelva manualmente**.
  - Todo dato hallado en Geneanet entra como `[Hipótesis pendiente de confirmación]` hasta comprobar su acta primaria.
