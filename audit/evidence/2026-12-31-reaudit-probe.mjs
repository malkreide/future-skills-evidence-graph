// Re-Audit 2026-12-31: Zustände, die die früheren Messläufe auslassen (offene Aufklapper, Fehlerzustand, Netzdiagramm, Lehrenden-Sicht, Abstandsregel WCAG 2.5.8).
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
const { chromium } = createRequire(process.env.PW_FROM || import.meta.url)('playwright');
const B = 'http://localhost:8123/', out = { errors: [] }, b = await chromium.launch();
const open = async (path, w = 1280, h = 900, block = false) => { const p = await b.newPage({ viewport: { width: w, height: h } }); p.on('pageerror', e => out.errors.push(e.message)); if (block) await p.route('**/data/index.json*', r => r.abort()); await p.goto(B + path); await p.waitForTimeout(800); return p; };
const contrast = p => p.evaluate(() => {
  const L = c => { const v = c.map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
  const X = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true });
  const P = s => { X.clearRect(0, 0, 1, 1); X.fillStyle = s; X.fillRect(0, 0, 1, 1); const d = [...X.getImageData(0, 0, 1, 1).data]; return [d[0], d[1], d[2], d[3] / 255]; };
  const bg = e => { while (e) { const c = P(getComputedStyle(e).backgroundColor); if (c[3] > 0) return c.slice(0, 3); e = e.parentElement; } return [255, 255, 255]; };
  const R = (a, c) => { const x = L(a), y = L(c); return +((Math.max(x, y) + .05) / (Math.min(x, y) + .05)).toFixed(2); };
  const low = new Set(); let n = 0;
  document.querySelectorAll('body *').forEach(e => { if (!e.getClientRects().length || e.disabled || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return; const s = getComputedStyle(e); if (s.visibility === 'hidden') return; n++; const svg = e instanceof SVGElement; const r = R(P(svg ? s.fill : s.color).slice(0, 3), bg(e)); if (r < 4.5) low.add((svg ? 'svg:' : '') + (e.getAttribute('class') || e.tagName) + ' ' + r); });
  return { n, low: [...low] }; });
const both = async (p, k) => { await p.waitForTimeout(250); out.contrast[k] = { hell: await contrast(p) }; await p.click('#themeToggle'); await p.waitForTimeout(400); out.contrast[k].dunkel = await contrast(p); };
const details = p => p.evaluate(() => document.querySelectorAll('details').forEach(d => d.open = true));
out.contrast = {};
await Promise.all([
  (async () => { const p = await open('index.html'); await details(p); await both(p, 'offen'); })(),
  (async () => { const p = await open('index.html'); await p.click('[data-lp21-view=radar]'); await both(p, 'netz'); })(),
  (async () => { const p = await open('index.html'); await p.selectOption('#audienceFilter', 'educator'); await details(p); await both(p, 'lehrende'); })(),
  (async () => { const p = await open('index.html'); await p.fill('#searchInput', 'zzzz'); await p.waitForTimeout(300); out.empty = await p.locator('#skillList').innerText(); await both(p, 'leer'); })(),
  (async () => { const p = await open('index.html', 1280, 900, true); await both(p, 'ladefehler'); })(),
  (async () => { const p = await open('einreichen.html'); await p.click('#submitBtn'); await details(p); await both(p, 'formularfehler'); })(),
  (async () => { out.loadErr = {}; for (const [w, h] of [[375, 812], [1280, 720], [1280, 900], [1920, 1080]]) { const p = await open('index.html', w, h, true); out.loadErr[w + 'x' + h] = await p.evaluate(() => { const r = document.querySelector('#loadError').getBoundingClientRect(); return [Math.round(r.top), Math.round(r.bottom), scrollY]; }); if (h === 720) await p.screenshot({ path: '/tmp/le.png' }); } })(),
  (async () => { out.searchView = {}; for (const [w, h] of [[375, 812], [1280, 720], [1280, 900], [1920, 1080]]) { const p = await open('index.html', w, h); await p.click('#searchInput'); await p.keyboard.type('resilienz'); await p.waitForTimeout(400); out.searchView[w + 'x' + h] = await p.evaluate(() => { const t = s => Math.round(document.querySelector(s).getBoundingClientRect().top); return { suche: t('#searchInput'), karte: t('.skill-card'), trefferzahl: t('#filterSummary'), scrollY }; }); if (w === 375 || h === 900) await p.screenshot({ path: `/tmp/s${w}.png` }); } })(),
  ...['index.html', 'einreichen.html', 'architektur.html'].map(async path => { const p = await open(path, 375, 812); await details(p); await p.waitForTimeout(200);
    (out.targets ??= {})[path] = await p.evaluate(() => { const T = [...document.querySelectorAll('a[href],button,select,input,summary,[role=button],[tabindex="0"]')].filter(e => e.getClientRects().length && !e.classList.contains('skip-link')).map(e => ({ e, r: e.getBoundingClientRect() }));
      return T.filter(t => t.r.height < 24 || t.r.width < 24).map(t => { const c = [t.r.x + t.r.width / 2, t.r.y + t.r.height / 2]; const hit = T.find(o => { if (o === t || o.e.contains(t.e) || t.e.contains(o.e)) return false; const small = o.r.height < 24 || o.r.width < 24; if (small) return Math.hypot(o.r.x + o.r.width / 2 - c[0], o.r.y + o.r.height / 2 - c[1]) < 24; const dx = Math.max(o.r.left - c[0], 0, c[0] - o.r.right), dy = Math.max(o.r.top - c[1], 0, c[1] - o.r.bottom); return Math.hypot(dx, dy) < 12; });
        const par = t.e.parentElement; const inline = getComputedStyle(t.e).display === 'inline' && [...par.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 3);
        return [t.e.textContent.trim().slice(0, 45), par.tagName + '.' + par.className, Math.round(t.r.width) + 'x' + Math.round(t.r.height), inline ? 'im Fliesstext' : 'eigenständig', hit ? 'zu nah: ' + hit.e.textContent.trim().slice(0, 30) : 'Abstand ok']; }); }); }),
  (async () => { const p = await open('index.html'); await details(p); out.english = await p.evaluate(() => { const f = {}; const re = /\b(growing|emerging|stable|gap|mapping\w*|future evidence|curriculum|framework\w*|claims?|score|review\w*|source|method \d\S*|evidence_\w+|very_low|low|moderate|high|peer[- ]reviewed|candidate|draft|active)\b/gi; for (const s of state.skills) { selectSkill(s.id); document.querySelectorAll('#detailPane details').forEach(d => d.open = true); const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); while (w.nextNode()) { const t = w.currentNode, e = t.parentElement; if (!e.getClientRects().length || e.closest('[lang=en],script,style')) continue; for (const m of t.data.match(re) || []) (f[m.toLowerCase()] ??= new Set()).add(t.data.trim().slice(0, 90)); } } return Object.fromEntries(Object.entries(f).map(([k, v]) => [k, [v.size, ...[...v].slice(0, 3)]])); }); })(),
]);
await b.close(); writeFileSync('audit/evidence/2026-12-31-reaudit-probe.json', JSON.stringify(out, null, 1)); console.log(JSON.stringify(out, null, 1));
