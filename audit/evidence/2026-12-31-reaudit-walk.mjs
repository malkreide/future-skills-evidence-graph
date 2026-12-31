// Re-Audit 2026-12-31 (Phase C): gleiche Messungen wie 2026-12-31-audit-walk.mjs; angepasst nur ageFilter (durch lp21CycleFilter ersetzt) und der Ort der Lademeldung (#loadError).
// Start: python -m http.server 8123 -d public ; node audit/evidence/2026-12-31-audit-walk.mjs
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
const { chromium } = createRequire(process.env.PW_FROM || import.meta.url)('playwright');
const B = 'http://localhost:8123/', S = 'audit/screenshots/2026-12-31-reaudit-';
const b = await chromium.launch(), out = {};
const open = async (path, w = 1280, h = 900) => {
  const p = await b.newPage({ viewport: { width: w, height: h } });
  await p.addInitScript(() => { window.__lcp = 0; window.__cls = 0;
    new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lcp = e.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true });
    new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; }).observe({ type: 'layout-shift', buffered: true }); });
  await p.goto(B + path); await p.waitForTimeout(900); return p;
};
const active = p => p.evaluate(() => { const e = document.activeElement; return e.tagName + (e.id ? '#' + e.id : '') + (typeof e.className === 'string' && e.className ? '.' + e.className.trim() : ''); });
const contrast = p => p.evaluate(() => {
  const L = c => { const v = c.map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
  // Canvas rechnet color-mix()/color(srgb …) in 0–255 um; reines Zahlen-Parsen tut das nicht.
  const X = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true });
  const P = s => { X.clearRect(0, 0, 1, 1); X.fillStyle = s; X.fillRect(0, 0, 1, 1); const d = [...X.getImageData(0, 0, 1, 1).data]; return [d[0], d[1], d[2], d[3] / 255]; };
  const bg = e => { while (e) { const c = P(getComputedStyle(e).backgroundColor); if (c[3] > 0) return c.slice(0, 3); e = e.parentElement; } return [255, 255, 255]; };
  const R = (a, c) => { const x = L(a), y = L(c); return +((Math.max(x, y) + .05) / (Math.min(x, y) + .05)).toFixed(2); };
  let min = 99, minEl = '', low = [];
  document.querySelectorAll('body *').forEach(e => { if (!e.offsetParent || e.disabled || e.closest('[disabled]') || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return;
    const f = P(getComputedStyle(e).color); if (f.length < 3) return; const r = R(f.slice(0, 3), bg(e)); if (r < min) { min = r; minEl = e.className || e.tagName; } if (r < 4.5) low.push([e.className || e.tagName, r]); });
  const borders = {}; for (const s of ['#searchInput', '#statusFilter', '#urlInput', '#textInput', '#dropzone', '.theme-toggle']) { const e = document.querySelector(s); if (e) borders[s] = R(P(getComputedStyle(e).borderTopColor).slice(0, 3), bg(e.parentElement)); }
  return { minText: min, minEl, low, borders };
});
// 1. Struktur, Kontrast, Reflow, Zielgrössen, CWV je Seite
await Promise.all(['index.html', 'einreichen.html', 'architektur.html'].map(async path => {
  const p = await open(path), r = out[path] = {};
  Object.assign(r, await p.evaluate(() => ({ visibility: document.visibilityState, lang: document.documentElement.lang, title: document.title, h1: document.querySelectorAll('h1').length, main: document.querySelectorAll('main').length, skip: document.querySelector('.skip-link')?.getAttribute('href'), unnamedButtons: [...document.querySelectorAll('button')].filter(e => !e.textContent.trim() && !e.ariaLabel).length, lcp: Math.round(__lcp), cls: +__cls.toFixed(3), navCurrent: document.querySelectorAll('[aria-current]').length })));
  r.light = await contrast(p); await p.click('#themeToggle'); await p.waitForTimeout(400); r.dark = await contrast(p);
  const foc = []; for (let i = 0; i < 14; i++) { await p.keyboard.press('Tab'); foc.push(await p.evaluate(() => { const s = getComputedStyle(document.activeElement); return document.activeElement.tagName === 'BODY' ? 'body' : s.outlineStyle + ' ' + s.outlineWidth; })); } r.focusStyles = [...new Set(foc)];
  await p.setViewportSize({ width: 320, height: 700 }); await p.waitForTimeout(200); r.scrollWidth320 = await p.evaluate(() => document.documentElement.scrollWidth);
  await p.setViewportSize({ width: 375, height: 812 }); await p.waitForTimeout(200);
  r.targetsUnder24at375 = await p.evaluate(() => [...document.querySelectorAll('a,button,select,input,summary,[role=button]')].filter(e => { const x = e.getBoundingClientRect(); return x.width && x.height && x.height < 24; }).map(e => [e.id || e.textContent.trim().replace(/\s+/g, ' ').slice(0, 32), Math.round(e.getBoundingClientRect().height)]));
}));
// 2. Journeys auf der Startseite
const j = out.journeys = {};
for (const [name, w, h] of [['desktop', 1280, 900], ['mobile', 375, 812]]) {
  const p = await open('index.html', w, h), r = j[name] = {};
  r.pageScreens = await p.evaluate(() => +(document.documentElement.scrollHeight / innerHeight).toFixed(1));
  r.searchFieldTop = await p.evaluate(() => Math.round(document.querySelector('#searchInput').getBoundingClientRect().top));
  await p.fill('#searchInput', 'resilienz'); await p.waitForTimeout(400);
  await p.locator('#searchInput').scrollIntoViewIfNeeded();
  r.afterSearch = await p.evaluate(() => ({ summary: document.querySelector('#filterSummary').textContent, lp21Rows: document.querySelectorAll('#lp21TableBody tr').length, skillsTile: document.querySelector('#metricSkills').textContent, listBelowSearchPx: Math.round(document.querySelector('#skillList').getBoundingClientRect().top - document.querySelector('#searchInput').getBoundingClientRect().top), innerHeight }));
  if (name === 'desktop') await p.screenshot({ path: S + 'suche-ohne-sichtbares-ergebnis.png' });
  await p.click('#resetFilters');
  await p.locator('.skill-card').nth(2).focus(); await p.keyboard.press('Enter'); await p.waitForTimeout(700); r.focusAfterCardEnter = await active(p);
  await p.locator('#lp21MatrixBody button').nth(2).focus(); await p.keyboard.press('Enter'); await p.waitForTimeout(700); r.focusAfterMatrixEnter = await active(p);
  await p.keyboard.press('Tab'); r.nextTabAfterMatrix = await active(p);
}
{ // Tabs bis zur ersten Skill-Karte, mit und ohne Skip-Link; Pfeiltasten
  const p = await open('index.html'); let n = 0; while (n < 120) { await p.keyboard.press('Tab'); n++; if (/skill-card/.test(await active(p))) break; } j.tabsToFirstCard = n;
  await p.keyboard.press('ArrowDown'); j.focusAfterArrow = await active(p);
}
{ // Zustand in der URL
  const p = await open('index.html'); await p.evaluate(() => { document.querySelector('#advancedFilters').open = true; });
  j.url = {};
  for (const [id, v] of [['sortFilter', 'claims'], ['lp21CoverageFilter', 'Zukunftsluecke'], ['claimCountFilter', '3'], ['trendFilter', 'emerging'], ['qualityFilter', '0.5'], ['statusFilter', 'active'], ['lp21CycleFilter', 'Zyklus 1'], ['scoreFilter', '0.5']]) {
    await p.evaluate(([i, x]) => { const e = document.getElementById(i); e.value = x; e.dispatchEvent(new Event('input')); }, [id, v]);
    j.url[id] = await p.evaluate(() => location.search.replace(/skill=[^&]*&?/, '')); await p.click('#resetFilters'); }
  const n0 = await p.evaluate(() => history.length); await p.locator('.skill-card').nth(3).click(); await p.selectOption('#audienceFilter', 'learner'); j.historyEntriesAdded = await p.evaluate(() => history.length) - n0;
}
{ // Lehrenden-Sicht
  const p = await open('index.html'); await p.selectOption('#audienceFilter', 'educator'); await p.waitForTimeout(200);
  j.educator = await p.evaluate(() => document.querySelector('.lp21-summary').innerText.replace(/\s+/g, ' '));
  await p.locator('.lp21-comparison').screenshot({ path: S + 'lehrende-null-luecken.png' });
}
{ // Überlappung Suchfeld/Status je Breite
  const p = await open('index.html'); j.searchOverlapPx = {};
  for (const w of [768, 1024, 1280, 1366, 1440, 1920]) { await p.setViewportSize({ width: w, height: 900 }); await p.waitForTimeout(80);
    j.searchOverlapPx[w] = await p.evaluate(() => { const a = document.querySelector('#searchInput').getBoundingClientRect(), c = document.querySelector('#statusFilter').getBoundingClientRect(); return Math.abs(a.top - c.top) < 40 ? Math.round(a.right - c.left) : null; }); }
  await p.setViewportSize({ width: 1440, height: 900 }); await p.locator('.toolbar').screenshot({ path: S + 'suchfeld-ueberlappt.png' });
}
{ // Sprache und Evidenzpfad
  const p = await open('index.html');
  j.content = await p.evaluate(() => { const act = state.skills.filter(s => s.status === 'active'); const ids = new Set(act.flatMap(s => s.supporting_claim_ids)); const cl = state.claims.filter(c => ids.has(c.id));
    const res = { claims: cl.length, claimsWithGerman: cl.filter(c => c.statement_de).length, uncertaintyGerman: act.filter(s => s.uncertainty_de).length, trends: [...new Set(act.map(s => s.trend))], trendPills: [], claimsWithSourceLink: 0, claimsShown: 0, langEnElements: 0, unlinked: 0 };
    for (const s of act) { selectSkill(s.id, { scroll: false }); const d = document.querySelector('#detailPane'); res.trendPills.push([...d.querySelectorAll('.pill')].map(e => e.textContent).find(t => /^Trend/.test(t))); res.claimsShown += d.querySelectorAll('.claim').length; res.claimsWithSourceLink += d.querySelectorAll('.claim a').length; res.langEnElements += d.querySelectorAll('[lang=en]').length; }
    res.trendPills = [...new Set(res.trendPills)]; return res; });
  await p.locator('.detail').screenshot({ path: S + 'detail-evidenzpfad.png' });
}
{ // Formular
  const p = await open('einreichen.html', 375, 812); await p.click('#submitBtn'); j.formEmpty = [await p.textContent('#submitHint'), await active(p)];
  await p.fill('#urlInput', 'kaputt'); await p.click('#submitBtn'); j.formBadUrl = [await p.textContent('#submitHint'), await p.getAttribute('#urlInput', 'aria-invalid')];
}
{ // Gedrosselte CPU (4x): Reaktionszeit auf eine Filteraktion, Zeit zum Einlesen des Katalogs
  const p = await open('index.html', 375, 812); const c = await p.context().newCDPSession(p); await c.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  j.cpu4x = await p.evaluate(async () => { const e = document.querySelector('#statusFilter'); const m = []; for (const v of ['active', 'all', 'active', 'all']) { const t = performance.now(); e.value = v; e.dispatchEvent(new Event('input')); await new Promise(r => requestAnimationFrame(() => setTimeout(r))); m.push(Math.round(performance.now() - t)); }
    const txt = await (await fetch('./data/index.json')).text(); const t = performance.now(); JSON.parse(txt); return { filterMs: m, jsonBytes: txt.length, parseMs: Math.round(performance.now() - t) }; });
}
{ // Datenfehler
  const p = await b.newPage(); await p.route('**/data/index.json*', r => r.abort()); await p.goto(B + 'index.html'); await p.waitForTimeout(700); j.loadError = await p.textContent('#loadError'); j.loadErrorFunnel = (await p.textContent('#reviewFunnel')).trim(); j.loadErrorTop = await p.evaluate(() => Math.round(document.querySelector('#loadError').getBoundingClientRect().top));
}
await b.close();
writeFileSync('audit/evidence/2026-12-31-reaudit-walk.json', JSON.stringify(out, null, 1));
console.log(JSON.stringify(out, null, 1));
