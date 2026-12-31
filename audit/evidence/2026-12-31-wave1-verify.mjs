// Prüft die Fixes aus Welle 1 im Browser. Start wie 2026-12-31-audit-walk.mjs.
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
const { chromium } = createRequire(process.env.PW_FROM || import.meta.url)('playwright');
const B = 'http://localhost:8123/', out = { errors: [] }, b = await chromium.launch();
const open = async (path, w = 1280, h = 900) => { const p = await b.newPage({ viewport: { width: w, height: h } }); p.on('pageerror', e => out.errors.push(e.message)); await p.goto(B + path); await p.waitForTimeout(700); return p; };
const active = p => p.evaluate(() => { const e = document.activeElement; return e.tagName + ' ' + e.textContent.trim().slice(0, 30); });
for (const [n, w, h] of [['desktop', 1280, 900], ['mobile', 375, 812]]) {
  const p = await open('index.html', w, h), r = out[n] = {};
  await p.fill('#searchInput', 'resilienz'); await p.waitForTimeout(350); r.scrollY = await p.evaluate(() => scrollY);
  r.firstCardTop = await p.evaluate(() => Math.round(document.querySelector('.skill-card').getBoundingClientRect().top));
  r.searchToList = await p.evaluate(() => Math.round(document.querySelector('#skillList').getBoundingClientRect().top - document.querySelector('#searchInput').getBoundingClientRect().top));
  await p.click('#resetFilters'); await p.locator('.skill-card').nth(2).focus(); await p.keyboard.press('Enter'); await p.waitForTimeout(1800); r.cardEnter = await active(p);
  await p.locator('#lp21MatrixBody button').nth(2).focus(); await p.keyboard.press('Enter'); await p.waitForTimeout(3000); r.matrixEnter = await active(p); r.detailTop = await p.evaluate(() => Math.round(document.querySelector('#detailPane').getBoundingClientRect().top));
  await p.locator('.skill-card').nth(1).focus(); await p.keyboard.press('ArrowDown'); r.arrow = await active(p);
  await p.locator('.skill-card').nth(0).focus(); await p.locator('.skill-card').nth(0).press('End'); await p.waitForTimeout(100); r.end = await p.evaluate(() => { const c = document.activeElement.getBoundingClientRect(); return [c.top > -1, c.bottom < innerHeight + 1]; });
}
{ const p = await open('index.html'); out.claims = await p.evaluate(() => { let n = 0, ok = 0; for (const s of state.skills) { selectSkill(s.id); for (const c of document.querySelectorAll('#detailPane .claim')) { n++; if (c.querySelector('.claim-sources a[href]')) ok++; } } return { n, ok }; });
  out.overlap = {}; for (const w of [360, 720, 768, 1024, 1280, 1366, 1440, 1920]) { await p.setViewportSize({ width: w, height: 900 }); await p.waitForTimeout(60); out.overlap[w] = await p.evaluate(() => { const a = document.querySelector('#searchInput').getBoundingClientRect(), c = document.querySelector('#statusFilter').getBoundingClientRect(); return [Math.abs(a.top - c.top) < 40 ? Math.round(a.right - c.left) : 'eigene Zeile', document.documentElement.scrollWidth - innerWidth]; }); } }
{ const q = 'q=ki&status=active&audience=learner&age=z2&score=0.3&sort=claims&coverage=teilweise&claims=2&quality=0.4&trend=growing&cycle=Zyklus+2';
  const p = await open('index.html?' + q); out.roundTrip = await p.evaluate(q => { const now = new URLSearchParams(location.search); return [...new URLSearchParams(q)].filter(([k, v]) => now.get(k) !== v); }, q); }
{ const p = await open('index.html'); await p.selectOption('#audienceFilter', 'educator'); out.educator = await p.evaluate(() => document.querySelector('.lp21-summary').innerText.replace(/\s+/g, ' ')); await p.selectOption('#audienceFilter', 'learner'); out.learner = await p.evaluate(() => document.querySelector('.lp21-summary').innerText.replace(/\s+/g, ' ')); }
await b.close(); writeFileSync('audit/evidence/2026-12-31-wave1-verify.json', JSON.stringify(out, null, 1)); console.log(JSON.stringify(out));
