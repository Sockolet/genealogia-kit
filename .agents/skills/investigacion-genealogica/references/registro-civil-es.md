# Procedimiento de solicitudes al Registro Civil de España (Sede Electrónica MJusticia)

Este flujo automatiza la preparación de escritos de interés legítimo y el rellenado telemático de certificaciones literales (**Nacimiento, Matrimonio y Defunción**) en `sede.mjusticia.gob.es` usando **Cl@ve** en una ventana visible de Chromium.

---

## 1. Requisitos previos

1. Copiar `solicitudes-rc.example.json` a `solicitudes-rc.json` (ignorado por `.gitignore`, **nunca lo subas a Git**).
2. Rellenar el bloque `solicitante` con tus datos reales y la ruta a tu DNI en PDF (`dni_pdf`, o variable `DNI_PDF_PATH`, por defecto `~/Documents/DNI.pdf`).
3. Herramientas del sistema: `python3`, `node >= 20`, `chromium` (o Brave/Chrome), `rsvg-convert` (`librsvg2-bin`) y `pdfunite` (`poppler-utils`).

---

## 2. Preparar solicitudes y generar los PDFs con DNI

1. Añade una entrada al array `solicitudes` de `solicitudes-rc.json` con:
   - `id` único (p. ej. `01_nombre_nac_1905`)
   - `tipo`: `"nacimiento"`, `"matrimonio"` o `"defuncion"`
   - `registro_provincia`, `registro_municipio`
   - `inscrito`: `sexo` (`"1"` hombre, `"2"` mujer), `nombre`, `apellido1`, `apellido2`, `fecha_hecho` (`DD/MM/YYYY`), `padre`, `madre`
   - `cadena`: lista de generaciones que acredita tu interés legítimo directo
   - `finalidad` y `observaciones`
2. Genera los PDFs fusionados con el DNI:
   ```bash
   python3 scripts/generar_solicitudes_rc.py
   ```
   Crea `solicitudes-rc/<id>_con_dni.pdf`.

---

## 3. Restricciones reales conocidas del formulario web de MJusticia

- **Defunciones de nacidos antes de 1871:** el campo `fechaNacimiento` del formulario rechaza fechas anteriores a `1871` (*«La fecha no puede ser anterior a 1871»*). Solución: pon `"fecha_nacimiento_tecnica": "01/01/1871"` en `inscrito` e indica la fecha real o aproximada de nacimiento en `observaciones`.
- **Caracteres rechazados en `Finalidad`:** el formulario da error de formato con ordinales (`ª`, `º`) y guiones largos (`—`, `–`). El script `rellenar_solicitud_rc.mjs` los limpia automáticamente en `sanitizeText`, pero conviene evitarlos ya en `solicitudes-rc.json`.
- **Fechas aproximadas en registros pequeños:** muchos registros civiles locales solo comprueban la fecha técnica exacta y responden negativa si el año es aproximado (`~1895`). Si no tienes fecha exacta, intenta acotarla antes en prensa/BOP/FamilySearch o recurre al archivo parroquial/diocesano.

---

## 4. Envío asistido con Cl@ve (Chromium CDP)

1. Lanza Chromium con CDP en loopback:
   ```bash
   bash scripts/lanzar_navegador_auth.sh
   ```
2. En la pestaña de la Sede Electrónica del Ministerio de Justicia, inicia sesión manualmente con **Cl@ve** (móvil, permanente o certificado).
3. Lista los IDs configurados:
   ```bash
   node scripts/rellenar_solicitud_rc.mjs list
   ```
4. Rellena una solicitud para revisión manual antes de enviar:
   ```bash
   node scripts/rellenar_solicitud_rc.mjs fill <id_solicitud>
   ```
   O ejecuta en modo automático hasta obtener el resguardo (o en lote):
   ```bash
   node scripts/rellenar_solicitud_rc.mjs fill <id_solicitud> --submit
   node scripts/rellenar_solicitud_rc.mjs batch <id1> <id2> --submit
   ```
5. **Registro inmediato:** anota siempre el **Identificador de Solicitud**, **N.º de Expediente DICIREG** y **N.º de Registro de Entrada** en `solicitudes-rc/registro-enviadas.md` y actualiza `tramites-pendientes.md`.

---

## 5. Cuando recibas las certificaciones literales

1. Guarda el PDF original en `evidencias/registro-civil/` siguiendo la convención:
   `YYYY-MM-DD-municipio-tipo-nombre-apellidos.pdf`
2. Transcribe íntegramente el acta en un archivo `.txt` con el mismo nombre base (verificando visualmente la imagen, especialmente notas marginales de matrimonio, legitimación o defunción).
3. Actualiza `solicitudes-rc/registro-enviadas.md`, `tramites-pendientes.md`, el dossier `investigacion-*.md` y `datos/arbol.json`.

---

## 6. Plantilla de correo para archivos diocesanos, municipales o extranjeros

```text
Asunto: Solicitud de búsqueda y copia documental — [Nombre y apellidos] ([Año], [Localidad])

Estimado/a responsable del [Archivo / Registro Civil]:

Me dirijo a usted en el marco de una investigación genealógica familiar para solicitar información sobre la conservación y el procedimiento para obtener copia de la siguiente inscripción de mi ascendiente directo:

- Tipo de documento: [Partida de bautismo / matrimonio / defunción / expediente]
- Persona(s): [Nombre y apellidos completos]
- Fecha aproximada o exacta: [DD/MM/YYYY o horquilla]
- Lugar / Parroquia: [Parroquia, Municipio, Provincia]
- Padres conocidos (si constan): [Padre y Madre]

Agradezco de antemano su atención y quedo a disposición para aportar documentación acreditativa de parentesco o abonar las tasas administrativas correspondientes.

Un cordial saludo,
[Nombre completo]
```
