#!/usr/bin/env node
/**
 * Abre Brave/Chromium en un perfil aislado para que el usuario inicie sesión
 * manualmente en La Voz de Galicia (quiosco.lavozdegalicia.es) y guarda las
 * cookies de sesión en ~/.lavoz-mcp/config.json (0600).
 */

import { spawn, execSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { BASE_URL, saveConfig, checkSession } from './client.mjs';

function findBrowser() {
  for (const bin of ['brave', 'brave-browser', 'chromium', 'chromium-browser', 'google-chrome']) {
    try {
      const p = execSync(`command -v ${bin}`, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
      if (p) return p;
    } catch {}
  }
  throw new Error('No se encontró Brave ni Chromium en el sistema.');
}

async function waitForCdp(port, timeoutMs = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/json/list`);
      if (res.ok) {
        const list = await res.json();
        const page = list.find(t => t.type === 'page');
        if (page) return page;
      }
    } catch {}
    await new Promise(r => setTimeout(r, 400));
  }
  throw new Error('No se pudo conectar al navegador mediante CDP.');
}

async function getCookiesViaCdp(wsUrl) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl);
    ws.onopen = () => {
      ws.send(JSON.stringify({ id: 1, method: 'Network.getAllCookies', params: {} }));
    };
    ws.onmessage = ev => {
      const msg = JSON.parse(ev.data);
      if (msg.id === 1) {
        ws.close();
        if (msg.error) reject(new Error(msg.error.message));
        else resolve(msg.result?.cookies || []);
      }
    };
    ws.onerror = err => reject(err);
  });
}

export async function loginWithBrowser(timeoutSec = 240) {
  const browserBin = findBrowser();
  const port = 9224;
  const profileDir = fs.mkdtempSync(path.join(os.tmpdir(), 'lavoz-mcp-profile-'));

  console.error(`Abriendo ${path.basename(browserBin)} para iniciar sesión en La Voz de Galicia...`);
  console.error('Inicia sesión con tu cuenta de suscriptor en la ventana que se abrirá.');

  const proc = spawn(
    browserBin,
    [
      `--user-data-dir=${profileDir}`,
      '--remote-debugging-address=127.0.0.1',
      `--remote-debugging-port=${port}`,
      '--no-first-run',
      '--no-default-browser-check',
      '--new-window',
      `${BASE_URL}/historico.htm?fechaInicio=1930-06-11&fechaFin=1930-06-11&textoBusqueda=Coru%C3%B1a&orden=2`,
    ],
    { stdio: 'ignore' }
  );

  try {
    const page = await waitForCdp(port);
    const deadline = Date.now() + timeoutSec * 1000;

    while (Date.now() < deadline) {
      if (proc.exitCode !== null) {
        throw new Error('El navegador se cerró antes de completar el inicio de sesión.');
      }
      try {
        const listRes = await fetch(`http://127.0.0.1:${port}/json/list`);
        const pages = await listRes.json();
        const target = pages.find(t => t.type === 'page' && t.url.includes('lavozdegalicia.es')) || page;
        const allCookies = await getCookiesViaCdp(target.webSocketDebuggerUrl);
        const lvCookies = allCookies.filter(c => c.domain.includes('lavozdegalicia.es'));
        if (lvCookies.length > 0) {
          const cookieHeader = lvCookies.map(c => `${c.name}=${c.value}`).join('; ');
          saveConfig({ cookies: cookieHeader });
          const st = await checkSession();
          if (st.authenticated) {
            console.error('✅ Sesión de suscriptor verificada y guardada en ~/.lavoz-mcp/config.json');
            return { authenticated: true, cookiesCount: lvCookies.length };
          }
        }
      } catch {}
      await new Promise(r => setTimeout(r, 2000));
    }
    throw new Error(`Tiempo agotado (${timeoutSec}s) esperando el inicio de sesión de suscriptor.`);
  } finally {
    try { proc.kill('SIGTERM'); } catch {}
    await new Promise(r => setTimeout(r, 500));
    fs.rmSync(profileDir, { recursive: true, force: true });
  }
}

if (import.meta.url === `file://${process.argv[1]}`) {
  loginWithBrowser()
    .then(r => console.log(JSON.stringify(r, null, 2)))
    .catch(err => {
      console.error('Error:', err.message);
      process.exit(1);
    });
}
