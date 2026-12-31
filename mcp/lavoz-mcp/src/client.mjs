import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

export const BASE_URL = 'https://quiosco.lavozdegalicia.es';
export const CONFIG_DIR = path.join(os.homedir(), '.lavoz-mcp');
export const CONFIG_PATH = path.join(CONFIG_DIR, 'config.json');

export function loadConfig() {
  try {
    if (fs.existsSync(CONFIG_PATH)) {
      return JSON.parse(fs.readFileSync(CONFIG_PATH, 'utf8'));
    }
  } catch {}
  return {};
}

export function saveConfig(data) {
  fs.mkdirSync(CONFIG_DIR, { recursive: true, mode: 0o700 });
  const merged = { ...loadConfig(), ...data, updatedAt: new Date().toISOString() };
  fs.writeFileSync(CONFIG_PATH, JSON.stringify(merged, null, 2), { mode: 0o600 });
  return merged;
}

const PAGE_DELAY_MS = 300;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function defaultHeaders(cookies = '') {
  const h = {
    'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
    'Referer': `${BASE_URL}/historico.htm`,
    'Accept-Language': 'es-ES,es;q=0.9',
  };
  if (cookies) h['Cookie'] = cookies;
  return h;
}

export function cleanSummary(raw) {
  if (!raw) return '';
  return String(raw)
    .replace(/<font[^>]*><b>/gi, '**')
    .replace(/<\/b><\/font>/gi, '**')
    .replace(/<[^>]+>/g, '')
    .replace(/\r?\n/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

export async function searchHemeroteca({
  query,
  fechaInicio = '1882-01-04',
  fechaFin = '2025-12-31',
  page = 1,
  maxPages = 1,
  orden = 2,
}) {
  const cfg = loadConfig();
  const headers = defaultHeaders(cfg.cookies || '');
  const pagesToFetch = Math.min(Math.max(1, Number(maxPages) || 1), 10);
  const startPage = Math.max(1, Number(page) || 1);

  let totalHits = 0;
  const items = [];

  for (let p = startPage; p < startPage + pagesToFetch; p++) {
    const params = new URLSearchParams({
      fechaInicio,
      fechaFin,
      texto: query,
      inicio: String(p),
      orden: String(orden),
    });
    const url = `${BASE_URL}/historico/buscar?${params.toString()}`;
    const res = await fetch(url, { headers });
    if (res.status === 404) {
      break;
    }
    if (res.status === 401) {
      throw new Error('Sesión caducada o no iniciada (HTTP 401) al buscar en La Voz. Ejecuta login-with-browser o set-session-cookie.');
    }
    if (res.status === 403) {
      throw new Error('Acceso bloqueado (HTTP 403) al buscar en La Voz fuera del navegador. Renueva las cookies o consulta dentro de una pestaña autenticada CDP en quiosco.lavozdegalicia.es/historico.htm.');
    }
    if (!res.ok) {
      throw new Error(`Error HTTP ${res.status} al buscar en La Voz (${url})`);
    }
    const json = await res.json();
    totalHits = Number(json.totalHits || 0);
    const content = Array.isArray(json.content) ? json.content : [];
    if (content.length === 0) break;

    for (const entry of content) {
      const fields = {};
      for (const f of entry.field || []) {
        fields[f.name] = Array.isArray(f.value) ? f.value[0] : f.value;
      }
      const year = fields.FANO || (fields.FECHA ? fields.FECHA.slice(6, 10) : '');
      const month = fields.FMES ? String(fields.FMES).padStart(2, '0') : (fields.FECHA ? fields.FECHA.slice(3, 5) : '');
      const day = fields.FDIA ? String(fields.FDIA).padStart(2, '0') : (fields.FECHA ? fields.FECHA.slice(0, 2) : '');
      const isoDate = year && month && day ? `${year}-${month}-${day}` : '';
      const slashDate = year && month && day ? `${year}/${month}/${day}` : '';
      const pageFile = fields.NOMBREFICHERO ? `${String(fields.NOMBREFICHERO).toUpperCase()}.EPS` : '';
      const pdfUrl = slashDate && pageFile
        ? `${BASE_URL}/historico/pagina?fecha=${slashDate}&pagina=${encodeURIComponent(pageFile)}&formato=.pdf`
        : '';

      items.push({
        date: isoDate,
        edition: fields.EDICION || '',
        publication: fields.PUBLICACION || 'La Voz de Galicia',
        section: fields.SECCION || '',
        folio: fields.FOLIO || '',
        pageFile,
        pdfUrl,
        summary: cleanSummary(fields.summary || ''),
      });
    }

    if (items.length >= totalHits || p * 6 >= totalHits) break;
    if (p < startPage + pagesToFetch - 1) await sleep(PAGE_DELAY_MS);
  }

  return {
    query,
    fechaInicio,
    fechaFin,
    totalHits,
    returned: items.length,
    startPage,
    webUrl: `${BASE_URL}/historico.htm?fechaInicio=${fechaInicio}&fechaFin=${fechaFin}&textoBusqueda=${encodeURIComponent(query)}&orden=${orden}`,
    items,
  };
}

export async function checkSession(testDate = '1930/06/11') {
  const cfg = loadConfig();
  if (!cfg.cookies) {
    return { authenticated: false, reason: 'No hay cookies guardadas en ~/.lavoz-mcp/config.json. Ejecuta login primero.' };
  }
  const url = `${BASE_URL}/historico/status?formato=.pdf&fecha=${encodeURIComponent(testDate)}`;
  const res = await fetch(url, { headers: defaultHeaders(cfg.cookies) });
  if (res.ok) {
    return { authenticated: true, status: res.status, updatedAt: cfg.updatedAt || null };
  }
  const reasons = {
    401: 'Sesión no válida o caducada (HTTP 401). Vuelve a iniciar sesión.',
    403: 'Acceso bloqueado fuera del navegador (HTTP 403). Renueva las cookies o usa una pestaña autenticada CDP en historico.htm.',
    204: 'Sin sesión activa (HTTP 204). Vuelve a iniciar sesión.',
    402: 'La cuenta autenticada no tiene suscripción activa a la hemeroteca (HTTP 402).',
    409: 'Se alcanzó el límite mensual de descargas de la suscripción (HTTP 409).',
  };
  return {
    authenticated: false,
    status: res.status,
    reason: reasons[res.status] || `Respuesta inesperada HTTP ${res.status}`,
  };
}

export async function downloadPagePdf({ date, pageFile, outputPath, query = '', edition = '', folio = '' }) {
  const cfg = loadConfig();
  if (!cfg.cookies) {
    throw new Error('No autenticado. Ejecuta primero npm run login en lavoz-mcp o set-session-cookie.');
  }

  const slashDate = date.includes('/') ? date : date.replace(/-/g, '/');
  const normFile = pageFile.toUpperCase().endsWith('.EPS') ? pageFile.toUpperCase() : `${pageFile.toUpperCase()}.EPS`;

  // Check subscriber status first (same check the official viewer performs)
  const statusRes = await fetch(
    `${BASE_URL}/historico/status?formato=.pdf&fecha=${encodeURIComponent(slashDate)}`,
    { headers: defaultHeaders(cfg.cookies) }
  );
  if (statusRes.status === 401 || statusRes.status === 204) {
    throw new Error('Sesión caducada o no iniciada (HTTP 401/204). Ejecuta login de nuevo.');
  }
  if (statusRes.status === 403) {
    throw new Error('Acceso bloqueado (HTTP 403) fuera del navegador. Renueva las cookies o descarga desde una pestaña autenticada CDP en historico.htm.');
  }
  if (statusRes.status === 402) {
    throw new Error('Acceso restringido a suscriptores (HTTP 402).');
  }
  if (statusRes.status === 409) {
    throw new Error('Límite mensual de descargas alcanzado en tu cuenta (HTTP 409).');
  }

  const pdfUrl = `${BASE_URL}/historico/pagina?fecha=${slashDate}&pagina=${encodeURIComponent(normFile)}&formato=.pdf`;
  const res = await fetch(pdfUrl, { headers: defaultHeaders(cfg.cookies) });
  if (!res.ok) {
    throw new Error(`Error HTTP ${res.status} al descargar ${pdfUrl}`);
  }

  const buf = Buffer.from(await res.arrayBuffer());
  if (buf.length < 100 || !buf.subarray(0, 5).toString('ascii').startsWith('%PDF-')) {
    const preview = buf.subarray(0, 300).toString('utf8').replace(/\s+/g, ' ');
    throw new Error(`La respuesta no es un PDF válido (${buf.length} bytes). Inicio: ${preview}`);
  }

  const absOut = path.resolve(outputPath);
  fs.mkdirSync(path.dirname(absOut), { recursive: true });
  fs.writeFileSync(absOut, buf);

  const sourcePath = absOut.replace(/\.pdf$/i, '.source.json');
  const sourceMeta = {
    date,
    pageFile: normFile,
    edition,
    folio,
    query,
    download: {
      file: absOut,
      url: pdfUrl,
      bytes: buf.length,
    },
    downloaded_at: new Date().toISOString(),
  };
  fs.writeFileSync(sourcePath, JSON.stringify(sourceMeta, null, 2));

  return {
    file: absOut,
    sourceFile: sourcePath,
    bytes: buf.length,
    url: pdfUrl,
  };
}
