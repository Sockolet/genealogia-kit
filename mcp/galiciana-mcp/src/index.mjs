#!/usr/bin/env node
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { z } from 'zod';
import { defaultClient } from './client.mjs';

const server = new McpServer({
  name: 'galiciana',
  version: '1.0.0',
});

server.tool(
  'search-ocr',
  'Search the OCR full-text index of Galiciana (Biblioteca Dixital de Galicia: historical Galician newspapers, BOP A Coruña, books). No login required.',
  {
    query: z.string().describe('Search terms; wrap exact phrases in double quotes, e.g. "García López"'),
    yearFrom: z.string().optional().default('').describe('Start year (YYYY), optional'),
    yearTo: z.string().optional().default('').describe('End year (YYYY), optional'),
    onlyNewspapers: z.boolean().optional().default(false).describe('Restrict search to historical newspapers (Hemeroteca)'),
    limit: z.number().int().min(1).max(100).optional().default(25).describe('Max results to return'),
  },
  async args => {
    const res = await defaultClient.searchOcr(args);
    const lines = [
      `Galiciana OCR · Búsqueda: ${res.query}` + (res.yearFrom || res.yearTo ? ` (${res.yearFrom || '...'}–${res.yearTo || '...'})` : ''),
      `Resultados mostrados: ${res.returned}`,
      '',
    ];
    res.hits.forEach((h, i) => {
      lines.push(
        `${i + 1}. [path=${h.pathId}] ${h.title}` + (h.recordId ? ` (${h.recordId})` : ''),
        `   Visor: ${h.viewerUrl}`,
        ''
      );
    });
    return { content: [{ type: 'text', text: lines.join('\n') }] };
  }
);

server.tool(
  'list-issues-by-date',
  'List digitized newspaper issues published on a specific date in Galiciana (useful after finding a date in OldNews or Civil Registry).',
  {
    year: z.union([z.number().int(), z.string()]).describe('Year (YYYY)'),
    month: z.union([z.number().int(), z.string()]).optional().default('').describe('Month (1-12), optional'),
    day: z.union([z.number().int(), z.string()]).optional().default('').describe('Day (1-31), optional'),
  },
  async args => {
    const res = await defaultClient.listIssuesByDate(args);
    return { content: [{ type: 'text', text: JSON.stringify(res, null, 2) }] };
  }
);

server.tool(
  'get-issue-pages',
  'List page numbers and image IDs for a digitized issue/document in Galiciana given its pathId.',
  {
    pathId: z.string().describe('Numeric path ID from search-ocr or list-issues-by-date (e.g. "1139614")'),
    maxPages: z.number().int().min(1).max(200).optional().default(40).describe('Max pages to enumerate'),
  },
  async args => {
    const res = await defaultClient.getIssuePages(args);
    return { content: [{ type: 'text', text: JSON.stringify(res, null, 2) }] };
  }
);

server.tool(
  'download-page-image',
  'Download a full-resolution original JPG page from Galiciana and write its .source.json provenance metadata alongside it.',
  {
    imageId: z.string().describe('Numeric image ID from get-issue-pages'),
    outputPath: z.string().describe('Absolute path where the JPG should be saved'),
    pathId: z.string().optional().default('').describe('Parent issue pathId (recommended for Referer/metadata)'),
    title: z.string().optional().default('').describe('Publication title for metadata'),
    date: z.string().optional().default('').describe('Issue date (YYYY-MM-DD) for metadata'),
    query: z.string().optional().default('').describe('Search query that located this page'),
  },
  async args => {
    const res = await defaultClient.downloadPageImage(args);
    return { content: [{ type: 'text', text: JSON.stringify(res, null, 2) }] };
  }
);

const transport = new StdioServerTransport();
await server.connect(transport);
