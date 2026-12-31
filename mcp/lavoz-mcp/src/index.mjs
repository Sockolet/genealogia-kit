#!/usr/bin/env node
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { z } from 'zod';
import {
  searchHemeroteca,
  checkSession,
  saveConfig,
  downloadPagePdf,
} from './client.mjs';
import { loginWithBrowser } from './login.mjs';

const server = new McpServer({
  name: 'lavoz-hemeroteca',
  version: '1.0.0',
});

server.tool(
  'search-hemeroteca',
  'Search the historical OCR archive of La Voz de Galicia (1882-present) and return matching dates, editions, pages, OCR snippets, and PDF page filenames.',
  {
    query: z.string().describe('Search text; wrap exact phrases in double quotes, e.g. "García López"'),
    fechaInicio: z.string().optional().default('1882-01-04').describe('Start date (YYYY-MM-DD)'),
    fechaFin: z.string().optional().default('2025-12-31').describe('End date (YYYY-MM-DD)'),
    page: z.number().int().min(1).optional().default(1).describe('Starting result page (6 hits per page)'),
    maxPages: z.number().int().min(1).max(10).optional().default(2).describe('Number of result pages to fetch (max 10)'),
    orden: z.number().int().min(0).max(2).optional().default(2).describe('Sort order: 0 = default (historico.htm), 1 = relevance, 2 = chronological'),
  },
  async args => {
    const res = await searchHemeroteca(args);
    const lines = [
      `Búsqueda: ${res.query} (${res.fechaInicio} a ${res.fechaFin})`,
      `Total encontrados: ${res.totalHits} · Mostrando ${res.returned} (desde pág. ${res.startPage})`,
      `URL web: ${res.webUrl}`,
      '',
    ];
    res.items.forEach((it, idx) => {
      lines.push(
        `${idx + 1}. [${it.date}] ${it.edition || it.publication} · Pág. ${it.folio} (${it.section || 'sin sección'}) · pageFile=${it.pageFile}`,
        `   Extracto OCR: ${it.summary}`,
        ''
      );
    });
    return { content: [{ type: 'text', text: lines.join('\n') }] };
  }
);

server.tool(
  'check-session',
  'Check whether the saved La Voz de Galicia subscriber session in ~/.lavoz-mcp/config.json is currently valid for downloading PDFs.',
  {},
  async () => {
    const res = await checkSession();
    return { content: [{ type: 'text', text: JSON.stringify(res, null, 2) }] };
  }
);

server.tool(
  'set-session-cookie',
  'Save browser cookies copied from an authenticated quiosco.lavozdegalicia.es session into ~/.lavoz-mcp/config.json and verify subscriber access.',
  {
    cookies: z.string().describe('Cookie header string from an authenticated La Voz session'),
  },
  async ({ cookies }) => {
    saveConfig({ cookies });
    const st = await checkSession();
    return { content: [{ type: 'text', text: JSON.stringify(st, null, 2) }] };
  }
);

server.tool(
  'login-with-browser',
  'Open a visible local browser window on quiosco.lavozdegalicia.es so the user can sign in with their subscription and save the session cookies locally.',
  {
    timeoutSeconds: z.number().int().min(30).max(300).optional().default(180),
  },
  async ({ timeoutSeconds }) => {
    const res = await loginWithBrowser(timeoutSeconds);
    return { content: [{ type: 'text', text: JSON.stringify(res, null, 2) }] };
  }
);

server.tool(
  'download-page-pdf',
  'Download an authenticated historical page PDF from quiosco.lavozdegalicia.es and save its .source.json provenance metadata. Respects subscriber status and monthly download limits.',
  {
    date: z.string().describe('Publication date (YYYY-MM-DD or YYYY/MM/DD)'),
    pageFile: z.string().describe('Page filename from search-hemeroteca, e.g. G31P64.EPS'),
    outputPath: z.string().describe('Absolute path where the PDF should be saved'),
    query: z.string().optional().default('').describe('Search query that located this page'),
    edition: z.string().optional().default('').describe('Edition name, e.g. A Coruña'),
    folio: z.string().optional().default('').describe('Printed page number'),
  },
  async args => {
    const res = await downloadPagePdf(args);
    return { content: [{ type: 'text', text: JSON.stringify(res, null, 2) }] };
  }
);

const transport = new StdioServerTransport();
await server.connect(transport);
