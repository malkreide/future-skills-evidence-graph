// Prüft die zwei Restpunkte aus dem Re-Audit (USE-008). Start wie 2026-12-31-audit-walk.mjs.
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
const { chromium } = createRequire(process.env.PW_FROM || import.meta.url)('playwright');
const b = await chromium.launch(), out = { errors: [], suche: {}, ansicht: {} };
const open = async (w, h) => { const p = await b.newPage({ viewport: { width: w, height: h } }); p.on('pageerror', e => out.errors.push(e.message)); await p.goto('http://localhost:8123/index.html'); await p.waitForTimeout(700); return p; };
const p = await open(1280, 900);
for (const q of ['resilienz', 'datenkompetenz', 'lehrpersonen', 'selbst', 'ki', 'zzzz']) { await p.fill('#searchInput', q); await p.waitForTimeout(300); out.suche[q] = await p.evaluate(() => ({ liste: [...document.querySelectorAll('.skill-card')].map(e => state.skills.find(s => s.id === e.dataset.skillId)?.name_de), detail: document.querySelector('#detailPane h2')?.textContent })); }
await p.click('#resetFilters'); out.ohneSuche = await p.locator('.skill-card').count();
for (const [w, h] of [[320, 700], [375, 812], [768, 1024], [1280, 900]]) { const m = await open(w, h), r = out.ansicht[w] = {}; const top = s => m.evaluate(s => Math.round(document.querySelector(s).getBoundingClientRect().top), s);
  await m.click('#searchInput'); const before = await top('#searchInput'); await m.keyboard.type('resilienz'); await m.waitForTimeout(350); r.feldVerschoben = await top('#searchInput') - before;
  r.knopf = await m.evaluate(() => { const e = document.querySelector('#showResults'), x = e.getBoundingClientRect(); return [e.textContent, Math.round(x.top), Math.round(x.bottom), Math.round(x.height), innerHeight]; }); r.ueberlauf = await m.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  if (w === 375) await m.screenshot({ path: 'audit/screenshots/2026-12-31-wave3-suche-handy.png' });
  if (w === 1280) await m.screenshot({ path: '/tmp/d3.png' });
  if (r.knopf[3]) { await m.click('#showResults'); await m.waitForTimeout(1200); r.nachKlick = await m.evaluate(() => [document.activeElement.className, Math.round(document.querySelector('.skill-card').getBoundingClientRect().top)]);
    await m.fill('#searchInput', 'zzzz'); await m.waitForTimeout(300); r.leer = await m.textContent('#showResults'); await m.click('#showResults'); r.leerFokus = await m.evaluate(() => document.activeElement.id); await m.fill('#searchInput', ''); await m.waitForTimeout(300); r.versteckt = await m.locator('#showResults').isHidden(); } }
await b.close(); writeFileSync('audit/evidence/2026-12-31-wave3-verify.json', JSON.stringify(out, null, 1)); console.log(JSON.stringify(out));
