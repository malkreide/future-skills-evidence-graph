// Prüft die Fixes aus Welle 2 im Browser. Start wie 2026-12-31-audit-walk.mjs.
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
const { chromium } = createRequire(process.env.PW_FROM || import.meta.url)('playwright');
const B = 'http://localhost:8123/', out = { errors: [] }, b = await chromium.launch();
const open = async (path, w = 1280, h = 900, block = false) => { const p = await b.newPage({ viewport: { width: w, height: h } }); p.on('pageerror', e => out.errors.push(e.message)); if (block) await p.route('**/index.json', r => r.abort()); await p.goto(B + path); await p.waitForTimeout(700); return p; };
const txt = (p, s) => p.locator(s).innerText();
// USE-009
{ const p = await open('index.html', 375, 812, true), r = out.loadError = {};
  r.top = await p.evaluate(() => Math.round(document.querySelector('#loadError').getBoundingClientRect().top)); r.text = await txt(p, '#loadError');
  r.leftovers = await p.evaluate(() => (document.body.innerText.match(/wird geladen|werden geladen|build_site/g) || [])); r.tiles = await p.evaluate(() => [...document.querySelectorAll('.metrics span, .lp21-summary span')].map(e => e.textContent).join(''));
  await p.fill('#searchInput', 'ki'); await p.waitForTimeout(300); r.afterTyping = await txt(p, '#skillList');
  await p.click('#retryLoad'); await p.waitForTimeout(300); r.focusFailed = await p.evaluate(() => document.activeElement.id);
  await p.unroute('**/index.json'); await p.click('#retryLoad'); await p.waitForTimeout(900); r.recovered = [await p.locator('#loadError').isHidden(), await txt(p, '#resultCount'), await p.evaluate(() => document.activeElement.id)]; }
// USE-003
for (const [n, w, h] of [['desktop', 1280, 900], ['mobile', 375, 812]]) { const p = await open('index.html', w, h), r = out['back_' + n] = {};
  const sel = () => p.evaluate(() => new URLSearchParams(location.search).get('skill')); r.start = await sel(); const len = await p.evaluate(() => history.length);
  await p.selectOption('#lp21CycleFilter', 'Zyklus 2'); r.first = await sel();
  const m = p.locator('#lp21MatrixBody button').nth(5); await m.scrollIntoViewIfNeeded(); await p.waitForTimeout(300); const y = await p.evaluate(() => scrollY), id = await m.getAttribute('data-skill-id');
  await m.click(); await p.waitForTimeout(1800); r.opened = await sel(); r.added = await p.evaluate(() => history.length) - len;
  await p.goBack(); await p.waitForTimeout(700); r.back = await sel(); r.cycle = await p.inputValue('#lp21CycleFilter'); r.scrollDelta = Math.round(await p.evaluate(() => scrollY) - y); r.focusOnOpener = await p.evaluate(id => document.activeElement.dataset.skillId === id && !!document.activeElement.closest('#lp21MatrixBody'), id);
  await p.goForward(); await p.waitForTimeout(500); r.forward = await sel(); await p.click('.detail-back'); await p.waitForTimeout(700); r.button = await sel();
  r.buttonShown = await p.locator('.detail-back').isVisible(); if (r.buttonShown) { await p.click('.detail-back'); await p.waitForTimeout(900); r.buttonAtStart = await p.evaluate(() => location.pathname + ' ' + document.activeElement.className); }
  await p.locator('.skill-card').first().focus(); for (let i = 0; i < 4; i++) await p.keyboard.press('ArrowDown'); r.arrowsAdded = await p.evaluate(() => history.length) - len; }
// A11Y-007, USE-002
{ const p = await open('index.html'); out.lang = await p.evaluate(() => { const bad = [], en = /\b(the|and|of|that|with|for)\b/i; let marked = 0; for (const s of state.skills) { selectSkill(s.id); marked += document.querySelectorAll('#detailPane [lang=en]').length; const w = document.createTreeWalker(document.querySelector('#detailPane'), NodeFilter.SHOW_TEXT); while (w.nextNode()) { const t = w.currentNode; if (en.test(t.data) && !t.parentElement.closest('[lang=en]')) bad.push(t.data.slice(0, 80)); if (t.parentElement.closest('[lang=en]') && /[äöüß]/.test(t.data)) bad.push('DE: ' + t.data.slice(0, 80)); } } return { marked, bad: [...new Set(bad)] }; });
  out.trends = await p.evaluate(() => [...new Set(state.skills.map(s => { selectSkill(s.id); return [...document.querySelectorAll('#detailPane .pill')].pop().textContent; }))]);
  // USE-004
  out.cycles = {}; for (const c of ['all', 'Zyklus 1', 'Zyklus 2', 'Zyklus 3']) { await p.selectOption('#lp21CycleFilter', c); out.cycles[c] = await p.evaluate(() => [document.querySelectorAll('.skill-card').length, document.querySelectorAll('#lp21MatrixBody button').length, document.querySelectorAll('#lp21TableBody tr').length, document.querySelector('#lp21MappingCount').textContent, document.querySelector('#lp21Scope').textContent]); }
  await p.click('#resetFilters'); await p.fill('#searchInput', 'resilienz'); await p.waitForTimeout(350); await p.click('[data-lp21-view=radar]'); out.search = [await p.locator('.skill-card').count(), await txt(p, '#lp21MappingCount')]; await p.locator('#lp21RadarPanel').screenshot({ path: '/tmp/radar1.png' });
  const q = await open('index.html?age=z1'); out.legacy = await q.evaluate(() => location.search); }
// A11Y-010
{ const p = await open('index.html', 375, 812); await p.evaluate(() => document.querySelectorAll('main details').forEach(d => d.open = true)); await p.waitForTimeout(200);
  out.small = await p.evaluate(() => [...document.querySelectorAll('button, summary, select, input, a[href]')].filter(e => e.offsetParent && !(e.tagName === 'A' && e.closest('p,li,td,small,.source'))).map(e => [e.tagName, (e.id || e.textContent.trim()).slice(0, 40), Math.round(e.getBoundingClientRect().height * 10) / 10]).filter(x => x[2] < 24)); out.pageOverflow = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  await p.evaluate(() => { scrollTo(0, 0); document.querySelectorAll('main details').forEach(d => d.open = false); }); await p.screenshot({ path: '/tmp/m.png', fullPage: true });
  const a = await open('architektur.html', 375, 812); out.arch = await a.evaluate(() => [Math.min(...[...document.querySelectorAll('.arch-node')].map(n => n.getBoundingClientRect().height)), document.documentElement.scrollWidth - innerWidth]); await a.screenshot({ path: '/tmp/arch.png' }); }
{ const p = await open('index.html'); await p.screenshot({ path: '/tmp/d.png', fullPage: true }); const e = await open('index.html', 1280, 900, true); await e.screenshot({ path: '/tmp/err.png' }); }
await b.close(); writeFileSync('audit/evidence/2026-12-31-wave2-verify.json', JSON.stringify(out, null, 1)); console.log(JSON.stringify(out, null, 1));
