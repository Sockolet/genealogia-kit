#!/usr/bin/env node
/**
 * CLI directa para usar lavoz-mcp desde terminal o en la misma sesión sin esperar recarga MCP.
 *
 * Ejemplos:
 *   node src/cli.mjs search '"García López"' --from 1940-01-01 --to 2025-12-31 --pages 3
 *   node src/cli.mjs status
 *   node src/cli.mjs login
 *   node src/cli.mjs download 1930-06-11 G11P2.EPS /ruta/salida.pdf
 */

import { searchHemeroteca, checkSession, downloadPagePdf } from './client.mjs';
import { loginWithBrowser } from './login.mjs';

const args = process.argv.slice(2);
const cmd = args[0];

function getFlag(name, def) {
  const idx = args.indexOf(name);
  return idx !== -1 && args[idx + 1] ? args[idx + 1] : def;
}

try {
  if (cmd === 'search') {
    const query = args[1];
    if (!query) throw new Error('Indica el texto a buscar');
    const res = await searchHemeroteca({
      query,
      fechaInicio: getFlag('--from', '1882-01-04'),
      fechaFin: getFlag('--to', '2025-12-31'),
      page: Number(getFlag('--page', '1')),
      maxPages: Number(getFlag('--pages', '2')),
      orden: Number(getFlag('--orden', '2')),
    });
    console.log(JSON.stringify(res, null, 2));
  } else if (cmd === 'status') {
    console.log(JSON.stringify(await checkSession(), null, 2));
  } else if (cmd === 'login') {
    console.log(JSON.stringify(await loginWithBrowser(), null, 2));
  } else if (cmd === 'download') {
    const [, date, pageFile, outputPath] = args;
    if (!date || !pageFile || !outputPath) {
      throw new Error('Uso: node src/cli.mjs download <YYYY-MM-DD> <GxxPyy.EPS> <ruta.pdf>');
    }
    const res = await downloadPagePdf({
      date,
      pageFile,
      outputPath,
      query: getFlag('--query', ''),
      edition: getFlag('--edition', ''),
      folio: getFlag('--folio', ''),
    });
    console.log(JSON.stringify(res, null, 2));
  } else {
    console.log('Uso: node src/cli.mjs [search <query> | status | login | download <date> <pageFile> <out.pdf>]');
  }
} catch (err) {
  console.error('Error:', err.message);
  process.exit(1);
}
