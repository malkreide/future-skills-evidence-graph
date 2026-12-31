// Re-Audit 2026-12-31: Steht der Skill, dessen Name den Suchbegriff enthält, in der Liste oben? Start wie 2026-12-31-audit-walk.mjs.
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
const { chromium } = createRequire(process.env.PW_FROM || import.meta.url)('playwright');
const b = await chromium.launch(), out = {}, p = await b.newPage({ viewport: { width: 1280, height: 900 } });
await p.goto('http://localhost:8123/index.html'); await p.waitForTimeout(800);
const names = () => p.evaluate(() => [...document.querySelectorAll('.skill-card')].map(e => (state.skills.find(s => s.id === e.dataset.skillId) || {}).label_de || e.querySelector('strong,h3,span')?.textContent));
for (const q of ['resilienz', 'kreativität', 'datenkompetenz', 'kooperation', 'kritisches denken', 'medienkompetenz', 'lehrpersonen', 'selbst']) { await p.fill('#searchInput', q); await p.waitForTimeout(350); out[q] = { treffer: await names(), detail: await p.evaluate(() => document.querySelector('#detailPane h2')?.textContent) }; }
await p.fill('#searchInput', ''); await p.waitForTimeout(300);
out.langMeta = await p.evaluate(() => { selectSkill(state.skills.find(s => /resilience/.test(s.id)).id); return [...document.querySelectorAll('#detailPane small, #detailPane .claim *')].filter(e => /outlook sections|Student agency|flexibility, and/.test(e.textContent) && !e.children.length).map(e => [e.tagName, e.textContent.slice(0, 60), e.closest('[lang]').lang]); });
await b.close(); writeFileSync('audit/evidence/2026-12-31-reaudit-search.json', JSON.stringify(out, null, 1)); console.log(JSON.stringify(out, null, 1));
