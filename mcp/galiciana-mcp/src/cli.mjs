#!/usr/bin/env node
/**
 * CLI directa para Galiciana (biblioteca.galiciana.gal).
 *
 * Ejemplos:
 *   node src/cli.mjs search '"García López"' --from 1900 --to 1930 --hemeroteca
 *   node src/cli.mjs issues 1920 1 15
 *   node src/cli.mjs pages 1139614
 *   node src/cli.mjs download 11239891 /ruta/salida.jpg --path 1139614
 */

import { defaultClient } from './client.mjs';

const args = process.argv.slice(2);
const cmd = args[0];

function getFlag(name, def = '') {
  const idx = args.indexOf(name);
  return idx !== -1 && args[idx + 1] ? args[idx + 1] : def;
}

try {
  if (cmd === 'search') {
    const query = args[1];
    if (!query) throw new Error('Indica el texto a buscar');
    const res = await defaultClient.searchOcr({
      query,
      yearFrom: getFlag('--from', ''),
      yearTo: getFlag('--to', ''),
      onlyNewspapers: args.includes('--hemeroteca'),
      limit: Number(getFlag('--limit', '25')),
    });
    console.log(JSON.stringify(res, null, 2));
  } else if (cmd === 'issues') {
    const [, year, month = '', day = ''] = args;
    if (!year) throw new Error('Uso: node src/cli.mjs issues <YYYY> [M] [D]');
    console.log(JSON.stringify(await defaultClient.listIssuesByDate({ year, month, day }), null, 2));
  } else if (cmd === 'pages') {
    const pathId = args[1];
    if (!pathId) throw new Error('Uso: node src/cli.mjs pages <pathId>');
    console.log(JSON.stringify(await defaultClient.getIssuePages({ pathId, maxPages: Number(getFlag('--max', '40')) }), null, 2));
  } else if (cmd === 'download') {
    const [, imageId, outputPath] = args;
    if (!imageId || !outputPath) throw new Error('Uso: node src/cli.mjs download <imageId> <salida.jpg> [--path <pathId>]');
    console.log(JSON.stringify(await defaultClient.downloadPageImage({
      imageId,
      outputPath,
      pathId: getFlag('--path', ''),
      title: getFlag('--title', ''),
      date: getFlag('--date', ''),
      query: getFlag('--query', ''),
    }), null, 2));
  } else {
    console.log('Uso: node src/cli.mjs [search <query> | issues <YYYY> [M] [D] | pages <pathId> | download <imageId> <salida.jpg>]');
  }
} catch (err) {
  console.error('Error:', err.message);
  process.exit(1);
}
