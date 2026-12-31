# Genealogia Kit

Kit completo y reproducible para realizar una **investigación genealógica rigurosa asistida por agentes de IA** (Antigravity, Claude Code, Codex, Cursor), especialmente orientado a **España y Galicia** con soporte para fuentes internacionales y diáspora americana.

Incluye:
- **Skill conversacional completa** (`.agents/skills/investigacion-genealogica/`) que empieza preguntándote los datos que ya conoces, organiza tus evidencias, aplica rigor documental y guía la investigación paso a paso.
- **4 servidores MCP listos para usar:**
  1. **`familysearch-mcp`** — Árbol, registros indexados, *full-text*, catálogo y descarga de imágenes originales de [FamilySearch](https://www.familysearch.org) (basado en `JonathanReiss15/familysearch-mcp` con mejoras de *rate-limit* y filtros de catálogo).
  2. **`galiciana-mcp`** — Búsqueda OCR, listado de números por fecha y descarga de originales JPG + metadato `.source.json` de [Galiciana (Biblioteca Dixital de Galicia)](https://biblioteca.galiciana.gal) (prensa gallega histórica y BOP de A Coruña, sin login).
  3. **`prensahistorica-mcp`** — Búsqueda OCR, listado por fecha y descarga de originales JPG + `.source.json` de la [Biblioteca Virtual de Prensa Histórica (MCU España)](https://prensahistorica.mcu.es) (prensa y boletines de toda España, sin login).
  4. **`lavoz-mcp`** — Búsqueda en la hemeroteca histórica de [*La Voz de Galicia*](https://quiosco.lavozdegalicia.es) (1882–presente) y descarga autenticada de páginas PDF para suscriptores.
- **Automatización del Registro Civil de España (Sede Electrónica MJusticia):** generación de escritos de interés legítimo unidos al DNI (`generar_solicitudes_rc.py`) y asistente de rellenado telemático con Cl@ve vía Chromium CDP (`rellenar_solicitud_rc.mjs`).
- **Motor de datos, GEDCOM 5.5.1 y árboles visuales:** fuente única de verdad en `datos/arbol.json` → exportador GEDCOM validado con sanitizado de privacidad y anonimización de personas vivas (`--public`) → **Árbol Directo** (compacto 6 generaciones y completo Gen 0..N en SVG/HTML interactivo/PDF) y **Árbol Extenso** (diagramas Graphviz por rama + directorio de fichas en HTML/PDF).

---

## Cómo empezar

### Opción A — Deja que tu agente lo instale y arranque contigo (recomendado)

Abre tu agente de IA (Antigravity, Claude Code, Codex, Cursor…) en una carpeta vacía y pégale directamente este prompt:

```text
Clona el repositorio https://github.com/Sockolet/genealogia-kit.git en la carpeta `mi-genealogia`, entra en ella y ejecuta `bash scripts/setup.sh` para instalar y compilar los 4 servidores MCP (familysearch, galiciana, prensahistorica y lavoz-hemeroteca).

Después lee `AGENTS.md` y la skill `.agents/skills/investigacion-genealogica/SKILL.md` (junto con sus referencias), indícame qué servidores MCP debo registrar según `mcp.example.json` si no puedes activarlos tú mismo, y comienza la Fase 0 entrevistándome para recoger los datos familiares que ya conozco y arrancar mi investigación genealógica desde cero.
```

> **Si ya tienes algunos datos anotados**, puedes añadirlos al final del mismo prompt (por ejemplo: nombres de tus padres/abuelos, municipios de origen y qué cuentas tienes disponibles: FamilySearch, La Voz de Galicia, Cl@ve) para acelerar el arranque.

### Opción B — Instalación manual paso a paso

1. **Instala las dependencias del sistema** (ver sección siguiente) y clona el repositorio:
   ```bash
   git clone https://github.com/Sockolet/genealogia-kit.git mi-genealogia
   cd mi-genealogia
   bash scripts/setup.sh
   ```

2. **Registra los servidores MCP en tu agente** usando `mcp.example.json` como plantilla (sustituyendo `/RUTA/ABSOLUTA/A/genealogia-kit` por tu ruta local).

3. *(Opcional)* **Prueba el pipeline con el árbol ficticio de demostración:**
   ```bash
   python3 scripts/exportar_gedcom.py --demo --output salida/demo.ged
   python3 scripts/generar_arbol_directo.py --ged salida/demo.ged --out-prefix salida/demo-directo
   python3 scripts/generar_arbol_extenso.py --ged salida/demo.ged --out-prefix salida/demo-extenso
   ```

4. **Abre la carpeta en tu agente de IA** y pásale este prompt para empezar (o continuar en futuras sesiones):
   ```text
   Lee `AGENTS.md` y aplica la skill `.agents/skills/investigacion-genealogica/SKILL.md`.
   Si todavía no existe `datos/arbol.json`, empieza por la Fase 0 preguntándome los datos familiares que ya conozco para inicializar mi árbol y el plan de búsqueda.
   Si ya existe, revisa `tramites-pendientes.md` y dime cuál es el siguiente paso prioritario.
   ```

---

## Requisitos del sistema

- **Node.js >= 20** y `npm`
- **Python 3.10+**
- **Chromium**, Brave o Google Chrome (para sesiones autenticadas CDP y exportación a PDF)
- **Graphviz** (`dot`) — para los diagramas de ramas del árbol extenso
- **Poppler** (`pdftotext`, `pdfunite`) y **`librsvg`** (`rsvg-convert`) — para leer PDFs y fusionar escritos del Registro Civil con el DNI

En Debian/Ubuntu/Arch:
```bash
# Debian / Ubuntu
sudo apt install python3 nodejs npm chromium graphviz poppler-utils librsvg2-bin

# Arch Linux
sudo pacman -S python nodejs npm chromium graphviz poppler librsvg
```

---

## Cómo funciona el método

El procedimiento completo está codificado en `AGENTS.md` y `.agents/skills/investigacion-genealogica/`:

1. **Evidencia primaria obligatoria:** toda partida, imagen o página de prensa se guarda en `evidencias/<fuente>/` con su `.source.json`. El OCR nunca sustituye a la lectura visual.
2. **Separación de certeza:** cada dato se etiqueta como `[Documentado]`, `[Documentado en prensa]` o `[Hipótesis pendiente de confirmación]`.
3. **Navaja de Ockham ante conflictos:** distingue hechos directos del acta frente a datos indirectos/de oídas de un declarante, conservando la lectura literal y evitando inventar homónimos sin respaldo documental.
4. **Barrido profundo en 6 frentes:** cuando una rama se bloquea, el agente cruza FamilySearch, Prensa Histórica (MCU), Galiciana, La Voz de Galicia, BOP, OldNews, Geneanet (con pausas prudentes de 6–8 s), Google Dorks, PARES, BNE, BOE, archivos diocesanos y registros de diáspora americana.
5. **Privacidad por defecto:** `.gitignore` protege tus datos personales (`datos/arbol.json`, `solicitudes-rc.json`, `evidencias/`, `solicitudes-rc/*.pdf`, `salida/`), y `exportar_gedcom.py --public` anonimiza automáticamente personas vivas y elimina rutas locales o DNI antes de subir el GEDCOM a Geneanet u otros portales.

---

## Servidores MCP incluidos

| Servidor | Ruta | Autenticación | Uso principal |
| --- | --- | --- | --- |
| `familysearch` | `mcp/familysearch-mcp/build/index.js` | Cuenta gratuita (navegador) | Árbol mundial, registros indexados, *full-text*, catálogo e imágenes |
| `galiciana` | `mcp/galiciana-mcp/src/index.mjs` | Ninguna (público) | Prensa histórica gallega y BOP A Coruña (OCR + JPG original) |
| `prensahistorica` | `mcp/prensahistorica-mcp/src/index.mjs` | Ninguna (público) | Prensa histórica y boletines de toda España (MCU) |
| `lavoz-hemeroteca` | `mcp/lavoz-mcp/src/index.mjs` | Búsqueda libre / PDF suscriptor | Hemeroteca de *La Voz de Galicia* (1882–presente) |

> **¿Por qué no hay MCP de Geneanet ni de `sede.dacoruna.gal`?** Geneanet usa protección Cloudflare y puede limitar cuentas ante scraping automatizado; la sede del BOP de A Coruña bloquea IP ante ráfagas. Ambos están cubiertos de forma segura mediante protocolos guiados en `.agents/skills/investigacion-genealogica/references/barrido-profundo.md` (y para el BOP de A Coruña se recomienda buscar primero a través de `galiciana-mcp`).

---

## Trámites en el Registro Civil de España

```bash
cp solicitudes-rc.example.json solicitudes-rc.json
# Edita solicitudes-rc.json con tus datos y la ruta a tu DNI.pdf

python3 scripts/generar_solicitudes_rc.py
bash scripts/lanzar_navegador_auth.sh   # Inicia sesión con Cl@ve en la pestaña de MJusticia
node scripts/rellenar_solicitud_rc.mjs list
node scripts/rellenar_solicitud_rc.mjs fill 01_manuel_garcia_nac_1928          # Rellena sin enviar
node scripts/rellenar_solicitud_rc.mjs fill 01_manuel_garcia_nac_1928 --submit # Rellena y envía
```

Ver guía completa en `.agents/skills/investigacion-genealogica/references/registro-civil-es.md`.

---

## Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Licencia y atribuciones

- Este repositorio se distribuye bajo licencia **MIT** (ver `LICENSE`).
- `mcp/familysearch-mcp/` deriva de [JonathanReiss15/familysearch-mcp](https://github.com/JonathanReiss15/familysearch-mcp) (licencia MIT), con ajustes de control de tasa en `full-text` y filtros de catálogo (`m.queryRequireDefault=on`).
