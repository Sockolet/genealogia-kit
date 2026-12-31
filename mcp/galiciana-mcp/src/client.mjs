import fs from 'node:fs';
import path from 'node:path';

export const BASE_URL = 'https://biblioteca.galiciana.gal';
export const LANG = 'gl';
const MIN_DELAY_MS = 1000;

const NAMED_ENTITIES = {
  amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ',
  aacute: 'á', eacute: 'é', iacute: 'í', oacute: 'ó', uacute: 'ú',
  Aacute: 'Á', Eacute: 'É', Iacute: 'Í', Oacute: 'Ó', Uacute: 'Ú',
  ntilde: 'ñ', Ntilde: 'Ñ', uuml: 'ü', Uuml: 'Ü', ccedil: 'ç', Ccedil: 'Ç',
  ordf: 'ª', ordm: 'º', iquest: '¿', iexcl: '¡', laquo: '«', raquo: '»',
  ndash: '–', mdash: '—',
};

export function decodeHtml(str = '') {
  return String(str)
    .replace(/&#x([0-9a-fA-F]+);/g, (_, hex) => String.fromCodePoint(parseInt(hex, 16)))
    .replace(/&#(\d+);/g, (_, dec) => String.fromCodePoint(parseInt(dec, 10)))
    .replace(/&([a-zA-Z]+);/g, (m, name) => NAMED_ENTITIES[name] ?? m)
    .replace(/\s+/g, ' ')
    .trim();
}

export class DigibibClient {
  constructor(baseUrl = BASE_URL, lang = LANG) {
    this.baseUrl = baseUrl.replace(/\/$/, '');
    this.lang = lang;
    this.cookies = new Map();
    this.lastRequestAt = 0;
  }

  baseHeaders(extra = {}) {
    const h = {
      'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
      'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
      'Accept-Language': 'es-ES,es;q=0.9,gl;q=0.8',
      'Sec-Fetch-Dest': 'document',
      'Sec-Fetch-Mode': 'navigate',
      'Sec-Fetch-Site': 'same-origin',
      ...extra,
    };
    const ck = this.cookieHeader();
    if (ck) h.Cookie = ck;
    return h;
  }

  cookieHeader() {
    return [...this.cookies.entries()].map(([k, v]) => `${k}=${v}`).join('; ');
  }

  absorbCookies(res) {
    const list = typeof res.headers.getSetCookie === 'function' ? res.headers.getSetCookie() : [];
    for (const c of list) {
      const nv = c.split(';')[0];
      const eq = nv.indexOf('=');
      if (eq > 0) this.cookies.set(nv.slice(0, eq).trim(), nv.slice(eq + 1).trim());
    }
  }

  async throttle() {
    const wait = this.lastRequestAt + MIN_DELAY_MS - Date.now();
    if (wait > 0) await new Promise(r => setTimeout(r, wait));
    this.lastRequestAt = Date.now();
  }

  async ensureSession() {
    if (this.cookies.size > 0) return;
    await this.throttle();
    const res = await fetch(`${this.baseUrl}/${this.lang}/inicio/inicio.do`, {
      headers: this.baseHeaders({ 'Sec-Fetch-Site': 'none' }),
    });
    this.absorbCookies(res);
    await res.text();
  }

  async fetchText(url, options = {}) {
    await this.ensureSession();
    await this.throttle();
    const res = await fetch(url, {
      ...options,
      headers: this.baseHeaders(options.headers || {}),
    });
    this.absorbCookies(res);
    const text = await res.text();
    if (!res.ok) {
      throw new Error(`HTTP ${res.status} en ${url}`);
    }
    return { status: res.status, url: res.url, text };
  }

  parseSearchHits(html) {
    const seen = new Set();
    const hits = [];
    const anchorRe = /<a\b[^>]*href="([^"]*catalogo_imagenes\/grupo\.do\?[^"]*path=(\d+)[^"]*)"[^>]*>/gi;
    for (const m of html.matchAll(anchorRe)) {
      const tag = m[0];
      const pathId = m[2];
      const titleAttr = tag.match(/data-analytics-recordtitle='([^']*)'/i)?.[1]
        || tag.match(/data-analytics-recordtitle="([^"]*)"/i)?.[1]
        || '';
      const groupAttr = tag.match(/data-analytics-grouptitle='([^']*)'/i)?.[1]
        || tag.match(/data-analytics-grouptitle="([^"]*)"/i)?.[1]
        || '';
      const recId = tag.match(/data-analytics-recordid='([^']*)'/i)?.[1]
        || tag.match(/data-analytics-recordid="([^"]*)"/i)?.[1]
        || '';

      if (seen.has(pathId)) continue;
      seen.add(pathId);

      // Extract nearby snippet/title fallback if analytics attributes are absent
      let title = decodeHtml(titleAttr);
      if (!title) {
        const ctx = html.slice(Math.max(0, m.index - 600), m.index);
        const hMatch = [...ctx.matchAll(/<(?:h\d|span|a)[^>]*class="[^"]*titulo[^"]*"[^>]*>([\s\S]*?)<\/(?:h\d|span|a)>/gi)].pop();
        if (hMatch) title = decodeHtml(hMatch[1].replace(/<[^>]+>/g, ' '));
      }

      hits.push({
        pathId,
        recordId: decodeHtml(recId),
        title: title || `Documento path=${pathId}`,
        groupTitle: decodeHtml(groupAttr),
        viewerUrl: `${this.baseUrl}/${this.lang}/catalogo_imagenes/grupo.do?path=${pathId}`,
      });
    }
    return hits;
  }

  async searchOcr({ query, yearFrom = '', yearTo = '', onlyNewspapers = false, limit = 25 }) {
    const form = new URLSearchParams({
      general_ocr: 'on',
      busq_general: query,
    });
    if (yearFrom) form.set('busq_rango0_fechainicial__fechafinal', String(yearFrom));
    if (yearTo) form.set('busq_rango1_fechainicial__fechafinal', String(yearTo));
    if (onlyNewspapers) form.set('secc_HEMEROTECA', 'on');

    const searchUrl = `${this.baseUrl}/${this.lang}/consulta/resultados_ocr.do`;
    const { text } = await this.fetchText(searchUrl, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        'Origin': this.baseUrl,
        'Referer': `${this.baseUrl}/${this.lang}/consulta/busqueda.do`,
      },
      body: form.toString(),
    });

    const hits = this.parseSearchHits(text).slice(0, Math.max(1, Math.min(Number(limit) || 25, 100)));
    return {
      source: 'Galiciana',
      query,
      yearFrom: yearFrom || null,
      yearTo: yearTo || null,
      onlyNewspapers,
      returned: hits.length,
      hits,
    };
  }

  async listIssuesByDate({ year, month = '', day = '' }) {
    const params = new URLSearchParams({ busq_anyo: String(year) });
    if (month) params.set('busq_mes', String(Number(month)));
    if (day) params.set('busq_dia', String(Number(day)));

    const url = `${this.baseUrl}/${this.lang}/publicaciones/listar_numeros.do?${params.toString()}`;
    const { text } = await this.fetchText(url, {
      headers: { Referer: `${this.baseUrl}/${this.lang}/inicio/inicio.do` },
    });

    const issues = this.parseSearchHits(text);
    return {
      source: 'Galiciana',
      date: [year, month ? String(month).padStart(2, '0') : null, day ? String(day).padStart(2, '0') : null]
        .filter(Boolean)
        .join('-'),
      url,
      count: issues.length,
      issues,
    };
  }

  async getIssuePages({ pathId, maxPages = 40 }) {
    const viewerUrl = `${this.baseUrl}/${this.lang}/catalogo_imagenes/grupo.do?path=${encodeURIComponent(pathId)}`;
    const first = await this.fetchText(viewerUrl, {
      headers: { Referer: `${this.baseUrl}/${this.lang}/inicio/inicio.do` },
    });

    const titleM = first.text.match(/<title>([\s\S]*?)<\/title>/i);
    const numPagsM = first.text.match(/numPags=(\d+)/i)
      || first.text.match(/de\s+(\d+)\s*<\/span>/i);
    const totalPages = numPagsM ? Number(numPagsM[1]) : null;

    const pages = [];
    const seenIds = new Set();

    const extractFromHtml = (html) => {
      const miniIds = [...html.matchAll(/media\/object-(?:miniature|view)\.do\?[^"'\s<>]*id=(\d+)/gi)].map(m => m[1]);
      for (const id of miniIds) {
        if (seenIds.has(id)) continue;
        seenIds.add(id);
        pages.push({
          pageNumber: pages.length + 1,
          imageId: id,
          imageUrl: `${this.baseUrl}/${this.lang}/media/object-view.do?id=${id}&formato=jpg&registrardownload=0`,
        });
      }
    };

    extractFromHtml(first.text);

    // Digibib thumbnail view shows 12 pages per step (posicion=1, 13, 25, ...)
    const cap = Math.min(totalPages || pages.length, Math.max(1, Number(maxPages) || 40));
    let pos = 13;
    while (totalPages && pages.length < cap && pos <= totalPages) {
      const nextUrl = `${viewerUrl}&posicion=${pos}`;
      const nextRes = await this.fetchText(nextUrl, { headers: { Referer: viewerUrl } });
      const before = pages.length;
      extractFromHtml(nextRes.text);
      if (pages.length === before) break;
      pos += 12;
    }

    return {
      source: 'Galiciana',
      pathId: String(pathId),
      title: decodeHtml(titleM?.[1] || ''),
      viewerUrl,
      totalPages: totalPages || pages.length,
      returnedPages: pages.length,
      pages,
    };
  }

  async downloadPageImage({ imageId, pathId = '', outputPath, title = '', date = '', query = '' }) {
    await this.ensureSession();
    const viewerUrl = pathId
      ? `${this.baseUrl}/${this.lang}/catalogo_imagenes/grupo.do?path=${encodeURIComponent(pathId)}`
      : `${this.baseUrl}/${this.lang}/inicio/inicio.do`;

    if (pathId) {
      await this.fetchText(viewerUrl, {
        headers: { Referer: `${this.baseUrl}/${this.lang}/inicio/inicio.do` },
      });
    }

    const imageUrl = `${this.baseUrl}/${this.lang}/media/object-view.do?id=${encodeURIComponent(imageId)}&formato=jpg&registrardownload=0`;
    await this.throttle();
    const res = await fetch(imageUrl, {
      headers: this.baseHeaders({
        Accept: 'image/avif,image/webp,image/apng,image/*,*/*;q=0.8',
        Referer: viewerUrl,
        'Sec-Fetch-Dest': 'image',
        'Sec-Fetch-Mode': 'no-cors',
      }),
    });
    this.absorbCookies(res);
    if (!res.ok) {
      throw new Error(`Error HTTP ${res.status} al descargar imagen id=${imageId}`);
    }

    const buf = Buffer.from(await res.arrayBuffer());
    const isJpeg = buf.length > 100 && buf[0] === 0xff && buf[1] === 0xd8;
    const isPng = buf.length > 100 && buf[0] === 0x89 && buf[1] === 0x50;
    if (!isJpeg && !isPng) {
      throw new Error(`La respuesta no es una imagen válida (${buf.length} bytes, content-type=${res.headers.get('content-type')}).`);
    }

    const absOut = path.resolve(outputPath);
    fs.mkdirSync(path.dirname(absOut), { recursive: true });
    fs.writeFileSync(absOut, buf);

    const sourcePath = absOut.replace(/\.(jpe?g|png)$/i, '') + '.source.json';
    const meta = {
      source: 'Galiciana (Biblioteca Dixital de Galicia)',
      pathId: String(pathId || ''),
      imageId: String(imageId),
      title,
      date,
      query,
      viewerUrl,
      imageUrl,
      bytes: buf.length,
      downloaded_at: new Date().toISOString(),
    };
    fs.writeFileSync(sourcePath, JSON.stringify(meta, null, 2));

    return {
      file: absOut,
      sourceFile: sourcePath,
      bytes: buf.length,
      imageUrl,
    };
  }
}

export const defaultClient = new DigibibClient(BASE_URL, LANG);
