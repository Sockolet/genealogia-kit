---
name: investigacion-genealogica
description: "Conduce una investigación genealógica rigurosa de principio a fin (especialmente orientada a España y Galicia, con soporte internacional y diáspora): entrevista inicial para recoger los datos conocidos, búsqueda en FamilySearch, hemerotecas digitales (Galiciana, Prensa Histórica MCU, La Voz de Galicia), boletines, prensa y árboles colaborativos, tramitación de certificaciones literales en el Registro Civil de España (Sede Electrónica MJusticia), generación de GEDCOM 5.5.1 validado y árboles visuales (directo y extenso)."
---

# Investigación Genealógica Rigurosa (`investigacion-genealogica`)

Usa esta skill siempre que el usuario quiera **comenzar una búsqueda genealógica desde cero**, **continuar una investigación en curso**, **desbloquear una rama difícil**, **solicitar partidas al Registro Civil de España** o **actualizar y exportar su árbol genealógico**.

---

## Fase 0 — Arranque o continuación de sesión

### Si es una investigación nueva (no existe `datos/arbol.json`)
Antes de lanzar búsquedas, realiza una **entrevista breve y estructurada** al usuario (puedes usar preguntas agrupadas, sin pedir datos innecesarios):

1. **Punto de partida familiar:** nombre del titular (o persona raíz), padres, abuelos y bisabuelos que conozca, con fechas y lugares aproximados (municipio/parroquia/provincia) y cualquier documento o nota que ya tenga en casa.
2. **Geografía principal:** comunidades o provincias de España (p. ej. Galicia, Castilla, Andalucía, etc.) y posibles países de emigración/diáspora (Uruguay, Argentina, Brasil, Cuba, Venezuela, EE. UU.).
3. **Accesos disponibles:**
   - Cuenta gratuita de **FamilySearch** (imprescindible para `familysearch-mcp`).
   - Suscripción a **La Voz de Galicia** (opcional, para descargar PDFs con `lavoz-mcp`; la búsqueda funciona incluso sin login).
   - **Cl@ve / Certificado digital / DNI** si desea tramitar partidas literales ante el Registro Civil de España.
   - Cuentas opcionales en **Geneanet**, **Ancestry** o **MyHeritage**.
4. **Objetivo inmediato:** qué rama quiere priorizar primero (paterna, materna o ambas).

Con sus respuestas:
1. Inicializa `datos/arbol.json` (usando `datos/arbol.example.json` como esquema de referencia).
2. Inicializa `tramites-pendientes.md` desde `templates/tramites-pendientes.md` y `solicitudes-rc/registro-enviadas.md` desde `templates/registro-enviadas.md`.
3. Ejecuta el pipeline inicial (`exportar_gedcom.py`, `generar_arbol_directo.py`, `generar_arbol_extenso.py`) para verificar el punto de partida.
4. Propón un plan de ataque por ramas priorizando fuentes gratuitas/abiertas antes de solicitar partidas oficiales.

### Si la investigación ya está en marcha (existe `datos/arbol.json`)
Al iniciar cada sesión, lee primero:
1. `tramites-pendientes.md` — trámites en curso, respuestas negativas y bloqueos.
2. `solicitudes-rc/registro-enviadas.md` — expedientes ya enviados al Registro Civil.
3. `datos/arbol.json` — estado actual de personas, familias y notas.
4. El dossier temático `investigacion-*.md` de la rama en la que se vaya a trabajar.

---

## Fase 1 — Reglas obligatorias de rigor documental

### 1.1. Evidencia primaria siempre conservada
- Toda prueba localizada (Registro Civil, archivo parroquial/diocesano, FamilySearch, Galiciana, Prensa Histórica MCU, *La Voz de Galicia*, BOP, OldNews → fuente pública) **debe descargarse en `evidencias/<fuente>/`** en PDF o imagen de resolución completa junto a su metadato `.source.json`. **Nunca te conformes con un extracto OCR o una ficha indexada.**
- **Lee siempre las imágenes originales:** el OCR histórico y los índices transcritos cometen errores frecuentes (años desplazados como `1844`/`1864`, edades como `13`/`73`, apellidos deformados).

### 1.2. Separación estricta entre hechos probados e hipótesis
Etiqueta siempre cada afirmación en notas y dossieres:
- `[Documentado]` — partida literal del Registro Civil, acta parroquial original, padrón o documento primario verificado visualmente.
- `[Documentado en prensa]` — esquelas, noticias, censos electorales, quintas/reemplazos o boletines oficiales descargados.
- `[Hipótesis pendiente de confirmación]` — índices sin imagen, árboles de terceros (Geneanet/Ancestry/MyHeritage) o cruces indirectos. **Nunca enlaces una filiación no probada como confirmada en el GEDCOM público.**

### 1.3. Control de homónimos
En España y Galicia los homónimos son muy frecuentes. Antes de asignar un registro a una persona, contrasta al menos **dos anclas independientes**: cónyuge, padres, edad/año aproximado, domicilio/calle, oficio y parroquia. Documenta explícitamente los homónimos descartados en el dossier.

### 1.4. Navaja de Ockham ante conflictos documentales
No todos los datos de un mismo acta oficial tienen el mismo peso probatorio:
- **Hecho directo del acta:** el suceso inscrito en ese acto (fecha/lugar del hecho, testigos presentes).
- **Dato indirecto o de oídas:** lo declarado de memoria por un familiar, vecino o declarante sobre otra persona o un suceso pasado (edades en defunciones, nombres de abuelos o suegros ya fallecidos). Son habituales los lapsus orales o errores del escribiente, sobre todo cuando el declarante no sabía firmar.

**Regla de resolución:**
1. Cuando un único dato indirecto contradiga un conjunto convergente de evidencias independientes (mismo cónyuge, misma calle/parroquia, cronología coherente, padrones, BOP o escrituras) y **no exista ninguna otra prueba** de la versión discordante, **resuelve el conflicto por la hipótesis más parsimoniosa** (error del declarante o del escribiente) en lugar de inventar un «hermano fantasma» sin rastro documental.
2. **Límite:** no fusiones personas cuando existan pruebas positivas incompatibles (cónyuge, parroquia o cronología distintos); trátalas como homónimos.
3. **Trazabilidad obligatoria:** conserva siempre la lectura literal del acta discordante en las notas, prioriza explícitamente la hipótesis parsimoniosa en las búsquedas y mantén el cierre documental pendiente hasta obtener el acta directa del hecho.

### 1.5. Sesiones de navegador y límites éticos
- Si el usuario inicia sesión manualmente en un navegador aislado (FamilySearch, La Voz, Sede MJusticia, Geneanet), **no cierres el navegador ni borres el perfil temporal** hasta confirmación explícita del usuario.
- **Nunca intentes resolver ni evadir un CAPTCHA o Cloudflare Turnstile:** detente y pide al usuario que lo complete en la ventana visible.

---

## Fase 2 — Protocolo de barrido profundo para ramas bloqueadas

Cuando una búsqueda literal no dé resultados o una rama esté bloqueada, **no te detengas tras el primer intento**. Aplica de forma sistemática:

1. **Principios transversales (en todos los medios):**
   - **Nunca omitas apellidos frecuentes** (`García`, `López`, `Pérez`, `Rodríguez`, `Vázquez`, `Lorenzo`, `Fernández`, etc.): acota por parroquia, calle, cónyuge, década o índice alfabético.
   - **Prueba variantes ortográficas, transliteraciones gallego↔castellano, errores OCR y palabras partidas por salto de línea:** `g/j/x`, `b/v`, `y/i`, `ll/y`, `s/z/c`, tildes omitidas, búsqueda sin segundo apellido o solo por cónyuge/lugar. **En prensa escrita en columnas estrechas es muy frecuente que un nombre o apellido quede truncado con guión al final de línea** (p. ej. `Fer-` + salto de línea + `nández`, o `Ro-` + salto de línea + `dríguez`), lo que hace fallar cualquier búsqueda exacta por el apellido completo: compensa buscando por el otro apellido + nombre de pila, por localidad/calle + fecha aproximada o por fragmentos/prefijos cuando el buscador admita comodines.
   - **Cruza la red familiar completa:** cónyuges, hermanos, cuñados, hijos, padrinos, testigos y vecinos de la misma calle/parroquia.
2. **Los frentes de búsqueda:** lee [`references/barrido-profundo.md`](references/barrido-profundo.md) para el detalle técnico de:
   - **FamilySearch** (`familysearch` MCP)
   - **Prensa Histórica de España — MCU** (`prensahistorica` MCP)
   - **Galiciana** (`galiciana` MCP — prensa gallega y BOP A Coruña sin bloquear `sede.dacoruna.gal`)
   - **La Voz de Galicia** (`lavoz-hemeroteca` MCP)
   - **BOP / Boletines provinciales** (con cautela extrema, sin ráfagas)
   - **OldNews** (solo lectura del índice en navegador para descargar el original de fuente pública)
   - **Geneanet** (navegador CDP con pausas aleatorias de 6–8 s, sin scraping agresivo)
3. **Fuentes complementarias (España, Europa y Diáspora):** consulta [`references/fuentes-adicionales.md`](references/fuentes-adicionales.md) para Google Dorks, Google Books, Hemeroteca Digital BNE, PARES, BOE/Gazeta histórica, Catastro de Ensenada, Ancestry, MyHeritage, WikiTree, Find a Grave y registros migratorios de América.

---

## Fase 3 — Trámites oficiales (Registro Civil España y archivos eclesiásticos)

- Para **hechos desde 1871 en España**, gestiona las certificaciones literales mediante el flujo documentado en [`references/registro-civil-es.md`](references/registro-civil-es.md):
  1. Añade la solicitud en `solicitudes-rc.json` (nunca se sube a Git).
  2. Genera el escrito PDF unido al DNI con `python3 scripts/generar_solicitudes_rc.py`.
  3. Lanza Chromium CDP con `bash scripts/lanzar_navegador_auth.sh` para que el usuario se autentique con Cl@ve.
  4. Rellena/envía con `node scripts/rellenar_solicitud_rc.mjs fill <id> [--submit]` y registra el resguardo en `solicitudes-rc/registro-enviadas.md` y `tramites-pendientes.md`.
- Para **hechos anteriores a 1871** (o cuando el Registro Civil devuelve negativa por fecha aproximada), pasa a **archivos diocesanos / parroquiales** (en Galicia: AHDS Santiago, Mondoñedo-Ferrol, Lugo, Ourense, Tui-Vigo; en el resto de España: archivo diocesano correspondiente).

---

## Fase 4 — Consolidación, GEDCOM y árboles visuales

Tras cada bloque de hallazgos:
1. Guarda las evidencias descargadas en `evidencias/<fuente>/` con su `.source.json` y transcribe las partidas clave del Registro Civil a `.txt`.
2. Actualiza el dossier temático `investigacion-<rama>.md` (usando `templates/investigacion-dossier.md`), `tramites-pendientes.md` y `datos/arbol.json` (sin enlazar hipótesis sin prueba primaria).
3. Regenera y valida el GEDCOM y los árboles visuales en un solo comando:
   ```bash
   python3 scripts/exportar_gedcom.py && \
   python3 scripts/generar_arbol_directo.py --max-gen 5 --out-prefix salida/arbol-directo-compacto && \
   python3 scripts/generar_arbol_directo.py --out-prefix salida/arbol-directo-completo && \
   python3 scripts/generar_arbol_extenso.py --out-prefix salida/arbol-extenso
   ```
4. Para subir el GEDCOM a plataformas públicas (Geneanet, etc.), exporta siempre con privacidad de personas vivas:
   ```bash
   python3 scripts/exportar_gedcom.py --public --output salida/arbol-publico.ged
   ```
5. Verifica: **1 sola componente conexa**, **0 individuos con `SEX U`**, **0 familias sin padres**, **sin rutas locales ni DNI en notas públicas**.
