#!/usr/bin/env node
/**
 * Asistente de autorrelleno para la Sede Electrónica del Ministerio de Justicia de España
 * (Certificados literales de Nacimiento, Matrimonio y Defunción en sesión autenticada
 * con Cl@ve en Chromium CDP).
 *
 * Uso:
 *   node scripts/rellenar_solicitud_rc.mjs list
 *   node scripts/rellenar_solicitud_rc.mjs fill <id_solicitud> [--submit] [--port 9223]
 *   node scripts/rellenar_solicitud_rc.mjs batch <id1> <id2> ... [--submit] [--port 9223]
 *   node scripts/rellenar_solicitud_rc.mjs attach <ruta_pdf> [--port 9223]
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const DEFAULT_CONFIG = path.join(ROOT, 'solicitudes-rc.json');
const DEFAULT_PDF_DIR = path.join(ROOT, 'solicitudes-rc');

function sanitizeText(str) {
  return String(str || '')
    .replace(/n\.º|N\.º|nº|Nº/g, 'num')
    .replace(/\.ª/g, '')
    .replace(/ª/g, 'a')
    .replace(/º/g, 'o')
    .replace(/[«»""()/:;—–-]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

async function getTarget(port = 9223, match = 'sede.mjusticia.gob.es') {
  const res = await fetch(`http://127.0.0.1:${port}/json/list`);
  const list = await res.json();
  const page = list.find(t => t.type === 'page' && t.url.includes(match)) || list.find(t => t.type === 'page');
  if (!page) throw new Error(`No se encontró pestaña abierta en 127.0.0.1:${port}`);
  return page;
}

class CDP {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.id = 0;
    this.pending = new Map();
  }
  connect() {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(this.wsUrl);
      this.ws.onopen = () => resolve();
      this.ws.onerror = reject;
      this.ws.onmessage = ev => {
        const msg = JSON.parse(ev.data);
        if (msg.id && this.pending.has(msg.id)) {
          const { res, rej } = this.pending.get(msg.id);
          this.pending.delete(msg.id);
          if (msg.error) rej(new Error(msg.error.message));
          else res(msg.result);
        }
      };
    });
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((res, rej) => {
      this.pending.set(id, { res, rej });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  async eval(expr) {
    const r = await this.send('Runtime.evaluate', {
      expression: expr,
      awaitPromise: true,
      returnByValue: true,
    });
    if (r.exceptionDetails) {
      throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    }
    return r.result?.value;
  }
  async waitFor(checkExpr, timeoutMs = 45000) {
    const start = Date.now();
    while (Date.now() - start < timeoutMs) {
      try {
        const ok = await this.eval(checkExpr);
        if (ok) return true;
      } catch {}
      await new Promise(r => setTimeout(r, 350));
    }
    throw new Error(`Timeout esperando: ${checkExpr}`);
  }
  async attachFile(selector, filePath) {
    await this.send('DOM.enable');
    const { root } = await this.send('DOM.getDocument', { depth: -1 });
    const { nodeId } = await this.send('DOM.querySelector', { nodeId: root.nodeId, selector });
    if (!nodeId) throw new Error(`No se encontró ${selector}`);
    await this.send('DOM.setFileInputFiles', { nodeId, files: [filePath] });
    await this.eval(`(() => {
      const el = document.querySelector(${JSON.stringify(selector)});
      if (el) {
        el.dispatchEvent(new Event('change', { bubbles: true }));
        if (typeof $ !== 'undefined') $(el).trigger('change');
      }
      return el?.files?.[0]?.name || null;
    })()`);
  }
  close() {
    this.ws?.close();
  }
}

function resolvePdfPath(reqId, pdfDir) {
  for (const suffix of ['_con_dni_signed.pdf', '_con_dni.pdf', '_solo.pdf']) {
    const candidate = path.join(pdfDir, `${reqId}${suffix}`);
    if (fs.existsSync(candidate)) return candidate;
  }
  throw new Error(`No se encontró PDF para ${reqId} en ${pdfDir}. Ejecuta primero scripts/generar_solicitudes_rc.py.`);
}

async function fillRequest(reqId, configPath, pdfDir, port = 9223, autoSubmit = false) {
  const cfg = JSON.parse(fs.readFileSync(configPath, 'utf8'));
  const sol = cfg.solicitante;
  const req = cfg.solicitudes.find(s => s.id === reqId);
  if (!req) throw new Error(`ID no encontrado en ${configPath}: ${reqId}`);

  const pdfPath = resolvePdfPath(reqId, pdfDir);
  const claveUrl = req.tipo === 'nacimiento'
    ? 'https://sede.mjusticia.gob.es/sereci/clave/initDatosGenerales?idMateria=NAC&idtramite=102&lang=es_es&idpagina=1215197884559'
    : req.tipo === 'matrimonio'
      ? 'https://sede.mjusticia.gob.es/sereci/clave/initDatosGenerales?idMateria=MAT&idtramite=103&lang=es_es&idpagina=1215197884559'
      : 'https://sede.mjusticia.gob.es/sereci/clave/initDatosGenerales?idMateria=DEF&idtramite=104&lang=es_es&idpagina=1215197884559';

  const target = await getTarget(port);
  const cdp = new CDP(target.webSocketDebuggerUrl);
  await cdp.connect();

  try {
    console.log(`[1/5] Navegando a ${req.tipo} (Cl@ve)...`);
    await cdp.eval(`location.href = ${JSON.stringify(claveUrl)}`);
    await cdp.waitFor(`!!document.getElementById('idTipoInteresado')`);

    console.log('[1/5] Rellenando Datos Generales (Tercero -> Fallecido Sí -> Otros)...');
    await cdp.eval(`(async () => {
      const tipo = document.getElementById('idTipoInteresado');
      tipo.value = '4';
      tipo.dispatchEvent(new Event('change', { bubbles: true }));
      const fal = document.getElementById('radioInscritoFallecido_2');
      if (fal) fal.click();
      const cal = document.getElementById('codCalidadSolicitante');
      if (cal) {
        cal.value = '4';
        cal.dispatchEvent(new Event('change', { bubbles: true }));
      }
      await new Promise(r => setTimeout(r, 300));
      document.getElementById('formDatosGenerales_siguiente').click();
    })()`);

    await cdp.waitFor(`!!document.getElementById('email')`);
    console.log('[2/5] Rellenando email del solicitante...');
    await cdp.eval(`(async () => {
      const email = document.getElementById('email');
      email.value = ${JSON.stringify(sol.email)};
      email.dispatchEvent(new Event('input', { bubbles: true }));
      email.dispatchEvent(new Event('change', { bubbles: true }));
      await new Promise(r => setTimeout(r, 200));
      document.getElementById('botonSiguiente').click();
    })()`);

    await cdp.waitFor(`!!document.getElementById('nombre') && !document.getElementById('email')`);
    console.log(`[3/5] Rellenando datos del inscrito (${req.inscrito.nombre || req.inscrito.conyuge1})...`);
    await cdp.eval(`(async () => {
      const setVal = (id, val) => {
        const el = document.getElementById(id);
        if (!el || !val) return;
        el.value = val;
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
      };
      const selectByText = async (id, substr, timeoutMs = 8000) => {
        const norm = s => s.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toUpperCase();
        const words = norm(substr).split(/[\\s,]+/).filter(w => w.length > 2);
        const start = Date.now();
        while (Date.now() - start < timeoutMs) {
          const el = document.getElementById(id);
          if (el && words.length) {
            const opt = Array.from(el.options).find(o => words.every(w => norm(o.text).includes(w)));
            if (opt) {
              el.value = opt.value;
              el.dispatchEvent(new Event('change', { bubbles: true }));
              return opt.text;
            }
          }
          await new Promise(r => setTimeout(r, 200));
        }
        return null;
      };
      const insc = ${JSON.stringify(req.inscrito)};
      setVal('sexo', insc.sexo);
      setVal('nombre', insc.nombre);
      setVal('apellido1', insc.apellido1);
      setVal('apellido2Ins', insc.apellido2);
      setVal('progenitorA', insc.padre);
      setVal('progenitorB', insc.madre);

      // En defunciones anteriores a 1871 el formulario rechaza fechaNacimiento < 01/01/1871
      const fechaNacVal = insc.fecha_nacimiento_tecnica || insc.fecha_hecho;
      setVal('fechaNacimiento', fechaNacVal);

      await selectByText('paisNacimiento', 'ESPAÑA');
      await selectByText('provinciaNacimiento', ${JSON.stringify(req.registro_provincia)});
      await selectByText('municipioNacimiento', ${JSON.stringify(req.registro_municipio)});
      await new Promise(r => setTimeout(r, 250));

      const btn = Array.from(document.querySelectorAll('button')).find(b => b.innerText.trim() === 'Siguiente');
      btn.click();
    })()`);

    await cdp.waitFor(`!!document.getElementById('tipoCertificado')`, 25000);
    console.log('[4/5] Rellenando Datos del Certificado (Literal, Otros, Finalidad)...');
    const fin = sanitizeText(req.finalidad);
    const obs = sanitizeText(req.observaciones);
    await cdp.eval(`(async () => {
      const selectByText = async (id, substr, timeoutMs = 8000) => {
        const norm = s => s.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toUpperCase();
        const words = norm(substr).split(/[\\s,]+/).filter(w => w.length > 2);
        const start = Date.now();
        while (Date.now() - start < timeoutMs) {
          const el = document.getElementById(id);
          if (el && words.length) {
            const opt = Array.from(el.options).find(o => words.every(w => norm(o.text).includes(w)));
            if (opt) {
              el.value = opt.value;
              el.dispatchEvent(new Event('change', { bubbles: true }));
              return opt.text;
            }
          }
          await new Promise(r => setTimeout(r, 200));
        }
        return null;
      };
      const setVal = (id, val) => {
        const el = document.getElementById(id);
        if (!el) return;
        el.value = val;
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
      };
      await selectByText('tipoCertificado', 'Literal');
      await selectByText('destinatario', 'Otros');
      await selectByText('motivo', 'Otros');
      setVal('finalidad', ${JSON.stringify(fin)});
      setVal('observaciones', ${JSON.stringify(obs)});

      if (document.getElementById('fechaHecho')) {
        setVal('fechaHecho', ${JSON.stringify(req.inscrito.fecha_hecho)});
        await selectByText('paisHecho', 'ESPAÑA');
        await selectByText('provinciaHecho', ${JSON.stringify(req.registro_provincia)});
        await selectByText('municipioHecho', ${JSON.stringify(req.registro_municipio)});
        const resEs = document.getElementById('radioTipoResidencia_2');
        if (resEs) resEs.click();
        const pi = document.getElementById('paisInscripcion');
        if (pi && pi.offsetParent === null) pi.classList.remove('is-invalid');
      }

      await new Promise(r => setTimeout(r, 300));
      const btn = Array.from(document.querySelectorAll('button')).find(b => b.innerText.trim() === 'Siguiente');
      btn.click();
    })()`);

    await cdp.waitFor(`!!document.getElementById('codViaNotificacion')`);
    console.log('[5/5] Seleccionando notificación Electrónica...');
    await cdp.eval(`(async () => {
      const el = document.getElementById('codViaNotificacion');
      const opt = Array.from(el.options).find(o => o.text.toUpperCase().includes('ELECTR'));
      el.value = opt.value;
      el.dispatchEvent(new Event('change', { bubbles: true }));
      await new Promise(r => setTimeout(r, 300));
      const btn = Array.from(document.querySelectorAll('button')).find(b => b.innerText.trim() === 'Siguiente');
      btn.click();
    })()`);

    await cdp.waitFor(`!!document.getElementById('fileUpload') || !!document.getElementById('formPaso2_enviarSolicitud')`, 30000);
    const hasFileUpload = await cdp.eval(`!!document.getElementById('fileUpload')`);
    if (hasFileUpload) {
      console.log(`[5/5] Adjuntando PDF: ${path.basename(pdfPath)}...`);
      await cdp.attachFile('#fileUpload', pdfPath);
      await cdp.waitFor(`!!document.getElementById('nombreDocumentoVO')?.value`, 15000);
      await new Promise(r => setTimeout(r, 500));

      if (!autoSubmit) {
        console.log('Formulario completo y PDF adjuntado. Revisa en Chromium y pulsa "Crear Solicitud" / confirmar.');
        return;
      }

      console.log('[6/6] Pulsando Crear Solicitud...');
      await cdp.eval(`document.getElementById('formPaso1-4_crear_solicitud').click()`);
      await cdp.waitFor(`!!document.getElementById('botonRegCivil') || !!document.getElementById('formPaso2_enviarSolicitud')`, 30000);
    } else if (!autoSubmit) {
      console.log('Formulario completo (sin pantalla de adjunto). Revisa en Chromium y pulsa "Enviar Solicitud".');
      return;
    }

    console.log('[6/6] Aceptando declaración responsable y enviando...');
    await cdp.eval(`(async () => {
      const cb2 = document.getElementById('formPaso2_serDatosSolicitudVO_interesLegitimo2');
      const cb3 = document.getElementById('formPaso2_serDatosSolicitudVO_interesLegitimo3');
      if (cb2 && !cb2.checked) cb2.click();
      if (cb3 && !cb3.checked) cb3.click();
      const btnRc = document.getElementById('botonRegCivil');
      if (btnRc && btnRc.offsetParent !== null) {
        btnRc.click();
        await new Promise(r => setTimeout(r, 300));
        const idioma = document.getElementById('codIdioma');
        if (idioma && Array.from(idioma.options).some(o => o.value === 'E')) {
          idioma.value = 'E';
          idioma.dispatchEvent(new Event('change', { bubbles: true }));
        }
      }
      await new Promise(r => setTimeout(r, 600));
      const submitBtn = Array.from(document.querySelectorAll('#formPaso2_enviarSolicitud')).find(b => b.offsetParent !== null) || document.getElementById('formPaso2_enviarSolicitud');
      submitBtn.click();
    })()`);

    await cdp.waitFor(`!!document.getElementById('formPaso3_generarJustificante')`, 60000);
    const receipt = await cdp.eval(`(document.body?.innerText || '').slice(0, 1200)`);
    console.log('Solicitud enviada con éxito. Resguardo:\n' + receipt);
  } finally {
    cdp.close();
  }
}

function parseFlags(argv) {
  const autoSubmit = argv.includes('--submit');
  let port = 9223;
  let configPath = DEFAULT_CONFIG;
  let pdfDir = DEFAULT_PDF_DIR;
  const positional = [];
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--submit') continue;
    if (a === '--port' && argv[i + 1]) { port = Number(argv[++i]); continue; }
    if (a === '--config' && argv[i + 1]) { configPath = path.resolve(argv[++i]); continue; }
    if (a === '--pdf-dir' && argv[i + 1]) { pdfDir = path.resolve(argv[++i]); continue; }
    positional.push(a);
  }
  return { autoSubmit, port, configPath, pdfDir, positional };
}

async function main() {
  const { autoSubmit, port, configPath, pdfDir, positional } = parseFlags(process.argv.slice(2));
  const [cmd, ...rest] = positional;

  if (cmd === 'list') {
    const cfg = JSON.parse(fs.readFileSync(configPath, 'utf8'));
    for (const s of cfg.solicitudes) {
      const lbl = s.inscrito.conyuge1 ? `${s.inscrito.conyuge1} x ${s.inscrito.conyuge2}` : `${s.inscrito.nombre} ${s.inscrito.apellido1}`;
      console.log(`Tanda ${s.tanda ?? '-'} | ${s.id} | ${s.tipo} | ${lbl} (${s.inscrito.fecha_hecho})`);
    }
  } else if (cmd === 'attach') {
    if (!rest[0]) throw new Error('Uso: node scripts/rellenar_solicitud_rc.mjs attach <ruta_pdf> [--port 9223]');
    const target = await getTarget(port);
    const cdp = new CDP(target.webSocketDebuggerUrl);
    await cdp.connect();
    try {
      await cdp.attachFile('#fileUpload', path.resolve(rest[0]));
      console.log('Archivo adjuntado:', path.resolve(rest[0]));
    } finally {
      cdp.close();
    }
  } else if (cmd === 'fill') {
    if (!rest[0]) throw new Error('Uso: node scripts/rellenar_solicitud_rc.mjs fill <id_solicitud> [--submit]');
    await fillRequest(rest[0], configPath, pdfDir, port, autoSubmit);
  } else if (cmd === 'batch') {
    if (!rest.length) throw new Error('Uso: node scripts/rellenar_solicitud_rc.mjs batch <id1> <id2> ... [--submit]');
    for (const id of rest) {
      console.log(`\n=== Procesando ${id} ===`);
      await fillRequest(id, configPath, pdfDir, port, autoSubmit);
    }
  } else {
    console.log('Uso: node scripts/rellenar_solicitud_rc.mjs [list | fill <id> [--submit] | batch <id1> <id2>... [--submit] | attach <pdf>] [--port 9223] [--config ruta.json]');
  }
}

main().catch(err => {
  console.error('Error:', err.message);
  process.exit(1);
});
