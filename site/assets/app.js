const DATA_INDEX_PATHS = ["./data/index.json", "../data/index.json"];

const state = {
  // False until the catalogue is there: nothing may render "0" or "no results"
  // for data that never arrived.
  loaded: false,
  sources: [],
  claims: [],
  skills: [],
  frameworks: [],
  reviewFunnel: null,
  selectedSkillId: null,
  selectedCycle: "all",
  lp21View: "matrix",
  // Arbeitsmarkt-Signale (market_signals in data/index.json): a separate layer
  // over the radar, off by default. Context, never evidence: nothing here feeds
  // a score. See docs/arbeitsmarkt-signale-methodik.md.
  marketSignals: null,
  signalLayer: false,
};

const els = {
  searchInput: document.querySelector("#searchInput"),
  statusFilter: document.querySelector("#statusFilter"),
  audienceFilter: document.querySelector("#audienceFilter"),
  scoreFilter: document.querySelector("#scoreFilter"),
  sortFilter: document.querySelector("#sortFilter"),
  lp21CoverageFilter: document.querySelector("#lp21CoverageFilter"),
  claimCountFilter: document.querySelector("#claimCountFilter"),
  qualityFilter: document.querySelector("#qualityFilter"),
  qualityValue: document.querySelector("#qualityValue"),
  trendFilter: document.querySelector("#trendFilter"),
  advancedFilters: document.querySelector("#advancedFilters"),
  advancedFilterBadge: document.querySelector("#advancedFilterBadge"),
  scoreValue: document.querySelector("#scoreValue"),
  skillList: document.querySelector("#skillList"),
  detailPane: document.querySelector("#detailPane"),
  resultCount: document.querySelector("#resultCount"),
  metricSkills: document.querySelector("#metricSkills"),
  metricClaims: document.querySelector("#metricClaims"),
  metricSources: document.querySelector("#metricSources"),
  metricClaimsNote: document.querySelector("#metricClaimsNote"),
  metricSourcesNote: document.querySelector("#metricSourcesNote"),
  metricCandidate: document.querySelector("#metricCandidate"),
  lp21CycleFilter: document.querySelector("#lp21CycleFilter"),
  lp21Radar: document.querySelector("#lp21Radar"),
  lp21RadarPanel: document.querySelector("#lp21RadarPanel"),
  lp21MatrixPanel: document.querySelector("#lp21MatrixPanel"),
  lp21MatrixHead: document.querySelector("#lp21MatrixHead"),
  lp21MatrixBody: document.querySelector("#lp21MatrixBody"),
  lp21MatrixFoot: document.querySelector("#lp21MatrixFoot"),
  lp21ViewButtons: [...document.querySelectorAll("[data-lp21-view]")],
  reviewFunnel: document.querySelector("#reviewFunnel"),
  radarTooltip: document.querySelector("#radarTooltip"),
  lp21TableBody: document.querySelector("#lp21TableBody"),
  lp21Average: document.querySelector("#lp21Average"),
  lp21GapCount: document.querySelector("#lp21GapCount"),
  lp21MappingCount: document.querySelector("#lp21MappingCount"),
  lp21Scope: document.querySelector("#lp21Scope"),
  loadError: document.querySelector("#loadError"),
  retryLoad: document.querySelector("#retryLoad"),
  lp21SummaryNote: document.querySelector("#lp21SummaryNote"),
  resetFilters: document.querySelector("#resetFilters"),
  filterSummary: document.querySelector("#filterSummary"),
  showResults: document.querySelector("#showResults"),
  themeToggle: document.querySelector("#themeToggle"),
  signalLayerToggle: document.querySelector("#signalLayerToggle"),
  signalSummary: document.querySelector("#signalSummary"),
  signalLegend: [...document.querySelectorAll(".signal-legend")],
  metricFilters: [...document.querySelectorAll(".metric-filter")],
};

// A selection re-renders the list, so we remember to move focus onto the
// freshly built selected card afterwards.
let focusSelectedCard = false;

// Default values for every filter control. Used to detect whether any filter is
// active (to enable the reset button) and to restore the pristine view.
const FILTER_DEFAULTS = {
  search: "",
  status: "all",
  audience: "all",
  score: "0",
  sort: "score",
  coverage: "all",
  claims: "0",
  quality: "0",
  trend: "all",
  cycle: "all",
};

// The advanced controls live inside a collapsed <details>. An active filter the
// user cannot see is a trap, so these keys drive the badge on the summary.
const ADVANCED_FILTER_KEYS = ["coverage", "claims", "quality", "trend"];

// Lehrplan-21-Zyklen als Altersspannen (Kindergarten–Sek I), nur für Skills ohne
// Lehrplan-Zuordnung, siehe skillMatchesCycle.
const LP21_CYCLE_AGES = { "Zyklus 1": [4, 8], "Zyklus 2": [8, 12], "Zyklus 3": [12, 15] };

// Links shared before the two cycle filters became one carried ?age=z1.
const LEGACY_AGE_PARAM = { z1: "Zyklus 1", z2: "Zyklus 2", z3: "Zyklus 3" };

// Maps URL query parameters to their controls so filter state is shareable and
// survives a page reload.
const URL_PARAM_MAP = {
  q: "searchInput",
  status: "statusFilter",
  audience: "audienceFilter",
  score: "scoreFilter",
  sort: "sortFilter",
  coverage: "lp21CoverageFilter",
  claims: "claimCountFilter",
  quality: "qualityFilter",
  trend: "trendFilter",
  cycle: "lp21CycleFilter",
};

async function fetchJson(path) {
  // no-cache statt no-store: mit ETag revalidieren (304 beim Zweitbesuch)
  // statt das groesste Asset jedesmal voll neu zu laden. [PERF-005]
  const response = await fetch(path, { cache: "no-cache" });
  if (!response.ok) {
    throw new Error(`Could not load ${path}`);
  }
  return response.json();
}

async function loadData() {
  for (const path of DATA_INDEX_PATHS) {
    try {
      const payload = await fetchJson(path);
      if (payload.skills && payload.claims && payload.sources && payload.frameworks) {
        return payload;
      }
    } catch (_) {
      // Try the next location. Pages serves index.json next to the page,
      // a local repository checkout serves it one level up.
    }
  }
  // For the console only; the page itself shows #loadError.
  throw new Error("data/index.json fehlt. Lokal erst `python scripts/build_site.py` ausführen und `public/` serven.");
}

function byId(records) {
  return new Map(records.map((record) => [record.id, record]));
}

function normalize(value) {
  return String(value || "").toLowerCase();
}

function statusLabel(status) {
  return status === "active" ? "Aktiv" : status === "candidate" ? "Kandidat" : "Veraltet";
}

function parseAgeRange(value) {
  const match = String(value || "").match(/^(\d+)\s*-\s*(\d+)$/);
  return match ? [Number(match[1]), Number(match[2])] : null;
}

// One rule for the list and the Lehrplan-21 comparison, so the same cycle gives
// the same skills in both: the reviewed curriculum mapping decides. Only a skill
// without one (a candidate) falls back to its age band.
function skillMatchesCycle(skill, cycle) {
  if (cycle === "all") return true;
  const mappings = lp21Mappings().filter((mapping) => mapping.skill_id === skill.id);
  if (mappings.length) return mappings.some((mapping) => (mapping.cycles || []).includes(cycle));
  return ageMatchesCycle(skill.age_range, cycle);
}

function ageMatchesCycle(ageRange, cycleKey) {
  const span = LP21_CYCLE_AGES[cycleKey];
  const range = parseAgeRange(ageRange);
  if (!span || !range) return false;
  return range[0] <= span[1] && range[1] >= span[0];
}

function scoreLabel(score) {
  return Number(score || 0).toFixed(2);
}

const prefersReducedMotion =
  window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function themeColors() {
  const styles = getComputedStyle(document.documentElement);
  const read = (name, fallback) => (styles.getPropertyValue(name).trim() || fallback);
  return {
    line: read("--line", "#d8e0dc"),
    // The radar's two series read the chart tokens, not the text tokens:
    // see --chart-evidence / --chart-lp21 in styles.css.
    evidence: read("--chart-evidence", "#315f9f"),
    lp21: read("--chart-lp21", "#1f7a5d"),
    // Third series, the labour-market corridor: --chart-signal.
    signal: read("--chart-signal", "#9a4a00"),
    text: read("--text", "#1e2524"),
    muted: read("--muted", "#65706d"),
    surface: read("--surface", "#ffffff"),
  };
}

// Turns a #rrggbb value into an rgba() string so the radar fills stay legible in
// both the light and dark themes.
function withAlpha(color, alpha) {
  const hex = color.replace("#", "");
  if (hex.length !== 6) return color;
  const r = parseInt(hex.slice(0, 2), 16);
  const g = parseInt(hex.slice(2, 4), 16);
  const b = parseInt(hex.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

const MOON_SVG =
  '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"/></svg>';
const SUN_SVG =
  '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';

function setTheme(theme) {
  const dark = theme === "dark";
  document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
  try {
    localStorage.setItem("fseg-theme", dark ? "dark" : "light");
  } catch (_) {
    // Storage may be unavailable (private mode); the toggle still works per session.
  }
  if (els.themeToggle) {
    els.themeToggle.setAttribute("aria-pressed", String(dark));
    els.themeToggle.setAttribute("aria-label", dark ? "Helles Design einschalten" : "Dunkles Design einschalten");
    const icon = els.themeToggle.querySelector(".theme-toggle-icon");
    const text = els.themeToggle.querySelector(".theme-toggle-text");
    // Show the icon of the mode you would switch *to*.
    if (icon) icon.innerHTML = dark ? SUN_SVG : MOON_SVG;
    if (text) text.textContent = dark ? "Hell" : "Dunkel";
  }
}

function currentControlValues() {
  return {
    search: els.searchInput.value.trim(),
    status: els.statusFilter.value,
    audience: currentAudience(),
    score: els.scoreFilter.value,
    sort: els.sortFilter ? els.sortFilter.value : FILTER_DEFAULTS.sort,
    coverage: els.lp21CoverageFilter ? els.lp21CoverageFilter.value : FILTER_DEFAULTS.coverage,
    claims: els.claimCountFilter ? els.claimCountFilter.value : FILTER_DEFAULTS.claims,
    quality: els.qualityFilter ? els.qualityFilter.value : FILTER_DEFAULTS.quality,
    trend: els.trendFilter ? els.trendFilter.value : FILTER_DEFAULTS.trend,
    cycle: els.lp21CycleFilter ? els.lp21CycleFilter.value : "all",
  };
}

function activeFilterCount() {
  const values = currentControlValues();
  return Object.keys(FILTER_DEFAULTS).filter((key) => String(values[key]) !== FILTER_DEFAULTS[key]).length;
}

function updateFilterControls() {
  const active = activeFilterCount();
  if (els.resetFilters) els.resetFilters.disabled = active === 0;
  updateAdvancedBadge();
}

// An active filter inside a collapsed <details> would silently shrink the list.
// The badge counts them, and the panel opens itself when one is set from a
// shared URL so the state is never hidden from the person reading it.
function updateAdvancedBadge() {
  if (!els.advancedFilterBadge) return;
  const values = currentControlValues();
  const count = ADVANCED_FILTER_KEYS.filter(
    (key) => String(values[key]) !== FILTER_DEFAULTS[key]
  ).length;
  els.advancedFilterBadge.hidden = count === 0;
  els.advancedFilterBadge.textContent = count === 1 ? "1 aktiv" : `${count} aktiv`;
  if (count && els.advancedFilters && !els.advancedFilters.open) {
    els.advancedFilters.open = true;
  }
}

function resetControls() {
  els.searchInput.value = FILTER_DEFAULTS.search;
  els.statusFilter.value = FILTER_DEFAULTS.status;
  els.audienceFilter.value = FILTER_DEFAULTS.audience;
  els.scoreFilter.value = FILTER_DEFAULTS.score;
  if (els.sortFilter) els.sortFilter.value = FILTER_DEFAULTS.sort;
  if (els.lp21CoverageFilter) els.lp21CoverageFilter.value = FILTER_DEFAULTS.coverage;
  if (els.claimCountFilter) els.claimCountFilter.value = FILTER_DEFAULTS.claims;
  if (els.qualityFilter) els.qualityFilter.value = FILTER_DEFAULTS.quality;
  if (els.trendFilter) els.trendFilter.value = FILTER_DEFAULTS.trend;
  if (els.lp21CycleFilter) els.lp21CycleFilter.value = FILTER_DEFAULTS.cycle;
}

function resetFilters() {
  resetControls();
  render();
}

// Reads filter + selection state from the URL so a shared link reopens the same
// view. Unknown or malformed values fall back to the control defaults.
function applyStateFromUrl() {
  const params = new URLSearchParams(location.search);
  for (const [param, elKey] of Object.entries(URL_PARAM_MAP)) {
    const control = els[elKey];
    if (!control || !params.has(param)) continue;
    const value = params.get(param);
    if (control.tagName === "SELECT") {
      if ([...control.options].some((option) => option.value === value)) control.value = value;
    } else {
      control.value = value;
    }
  }
  const legacyCycle = LEGACY_AGE_PARAM[params.get("age")];
  if (legacyCycle && !params.has("cycle") && els.lp21CycleFilter) els.lp21CycleFilter.value = legacyCycle;
  const skill = params.get("skill");
  if (skill) state.selectedSkillId = skill;
  // The view is presentation, not a filter: it survives a shared link but is
  // left alone by "Filter zurücksetzen".
  if (LP21_VIEWS.includes(params.get("view"))) state.lp21View = params.get("view");
  // Like the view, the layer is presentation: shareable, not reset as a filter.
  state.signalLayer = params.get("signale") === "1";
}

// Filters replace the current history entry, opening a skill adds one (push), so
// the back button returns to the previous skill instead of leaving the page.
function syncStateToUrl({ push = null } = {}) {
  const values = currentControlValues();
  const params = new URLSearchParams();
  // Written from the same map applyStateFromUrl reads, so a new filter cannot
  // be restorable but missing from the shared link.
  for (const param of Object.keys(URL_PARAM_MAP)) {
    const key = param === "q" ? "search" : param;
    if (String(values[key]) !== FILTER_DEFAULTS[key]) params.set(param, values[key]);
  }
  if (state.selectedSkillId) params.set("skill", state.selectedSkillId);
  if (state.lp21View !== LP21_VIEWS[0]) params.set("view", state.lp21View);
  if (state.signalLayer) params.set("signale", "1");
  const query = params.toString();
  const next = query ? `${location.pathname}?${query}` : location.pathname;
  if (push) window.history.pushState(push, "", next);
  else window.history.replaceState(window.history.state, "", next);
  syncedSearch = location.search;
}

let syncedSearch = null;

// Remembers on the entry being left where the reader was: the scroll position
// and the control that opened the skill, so "back" can restore both.
function rememberPosition(opener) {
  window.history.replaceState({ ...window.history.state, scrollY: window.scrollY, opener }, "");
}

function handlePopState(event) {
  // Jumping to an anchor also lands here, without a change of state.
  if (!state.loaded || location.search === syncedSearch) return;
  const entry = event.state || {};
  resetControls();
  state.selectedSkillId = null;
  state.lp21View = LP21_VIEWS[0];
  applyStateFromUrl();
  setLp21View(state.lp21View);
  setSignalLayer(state.signalLayer);
  render();
  const opener = entry.opener && [...document.querySelectorAll(`${entry.opener.scope} [data-skill-id]`)]
    .find((control) => control.dataset.skillId === entry.opener.id);
  const target = opener || els.skillList.querySelector(".skill-card.is-selected");
  if (target) target.focus({ preventScroll: true });
  if (Number.isFinite(entry.scrollY)) {
    // Again after the browser's own scroll restoration, which measured the
    // page before the re-render.
    window.scrollTo({ top: entry.scrollY, behavior: "instant" });
    requestAnimationFrame(() => window.scrollTo({ top: entry.scrollY, behavior: "instant" }));
  }
}

// First entry is the default view of the Lehrplan-21 comparison.
const LP21_VIEWS = ["matrix", "radar"];

function lp21Mappings() {
  return state.frameworks.filter((mapping) => mapping.framework_group === "Lehrplan 21");
}

function gapClass(label) {
  if (label === "gut abgedeckt") return "gap-good";
  if (label === "teilweise") return "gap-partial";
  return "gap-high";
}

// The data files are ASCII-encoded by convention (see
// docs/lehrplan21-coverage-methodik.md), so the stored coverage_label keeps the
// umlaut-free spelling. Map it to correct German for display only.
function coverageLabelText(label) {
  return label === "Zukunftsluecke" ? "Zukunftslücke" : label || "–";
}

// Greedy word-wrap for the full skill names drawn around the radar. Long names
// spill onto up to `maxLines` lines; any remainder is folded into the last line.
function wrapLabel(text, maxChars = 15, maxLines = 3) {
  const words = String(text || "").split(/\s+/).filter(Boolean);
  const lines = [];
  let current = "";
  for (const word of words) {
    const candidate = current ? `${current} ${word}` : word;
    if (current && candidate.length > maxChars) {
      lines.push(current);
      current = word;
    } else {
      current = candidate;
    }
  }
  if (current) lines.push(current);
  if (lines.length > maxLines) {
    const head = lines.slice(0, maxLines - 1);
    head.push(lines.slice(maxLines - 1).join(" "));
    return head;
  }
  return lines;
}

function currentAudience() {
  return els.audienceFilter ? els.audienceFilter.value : "all";
}

// The cycles describe learners; they never apply when viewing educators.
function selectedCycle() {
  if (currentAudience() === "educator" || !els.lp21CycleFilter) return "all";
  return els.lp21CycleFilter.value;
}

function skillAudience(skill) {
  return skill.audience || "learner";
}

// Search text per skill across its whole evidence path: the search field
// promises "Skill, Thema, Quelle", so claim statements and source titles/
// publishers must be findable too ("OECD" has to hit the skills it supports).
// Rebuilt lazily and invalidated on data load; the catalog is small enough to
// concatenate everything.
let searchIndex = null;

function invalidateSearchIndex() {
  searchIndex = null;
}

function buildSearchIndex() {
  const claimMap = byId(state.claims);
  const sourceMap = byId(state.sources);
  const index = new Map();
  for (const skill of state.skills) {
    const parts = [
      skill.name,
      skill.name_de || "",
      skill.definition,
      skill.definition_de || "",
      skill.age_range,
      skill.status,
      ...(skill.topics || []),
    ];
    const claimIds = [
      ...(skill.supporting_claim_ids || []),
      ...(skill.contradicting_claim_ids || []),
    ];
    for (const claimId of claimIds) {
      const claim = claimMap.get(claimId);
      if (!claim) continue;
      parts.push(claim.statement || "", claim.statement_de || "");
      for (const sourceId of claim.source_ids || []) {
        const source = sourceMap.get(sourceId);
        if (!source) continue;
        parts.push(source.title || "", source.publisher || "");
      }
    }
    index.set(skill.id, normalize(parts.join(" ")));
  }
  return index;
}

function filteredSkills() {
  const query = normalize(els.searchInput.value);
  const status = els.statusFilter.value;
  const audience = currentAudience();
  const cycle = selectedCycle();
  const score = Number(els.scoreFilter.value);
  if (query && !searchIndex) searchIndex = buildSearchIndex();

  return state.skills
    .filter((skill) => audience === "all" || skillAudience(skill) === audience)
    .filter((skill) => {
      if (!query) return true;
      const haystack = searchIndex.get(skill.id) || "";
      return haystack.includes(query);
    })
    .filter((skill) => status === "all" || skill.status === status)
    .filter((skill) => skillMatchesCycle(skill, cycle))
    .filter((skill) => Number(skill.evidence_score || 0) >= score)
    .filter((skill) => skillMatchesAdvanced(skill))
    .sort(searchComparator(query, skillComparator(els.sortFilter ? els.sortFilter.value : "score")));
}

function nameMatches(skill, query) {
  return normalize(`${skill.name} ${skill.name_de || ""}`).includes(query);
}

// The search also reads claims and sources, so a skill can match without being
// about the term. Skills that carry it in their name go first; within both
// groups the chosen order applies.
function searchComparator(query, compare) {
  if (!query) return compare;
  return (a, b) => Number(nameMatches(b, query)) - Number(nameMatches(a, query)) || compare(a, b);
}

// The Lehrplan-21 coverage lives on the mapping, not the skill: mappings point
// at skills via skill_id, and a skill's own framework_mapping_ids does not
// reliably list them. Educator skills carry no LP21 mapping at all -- the
// curriculum covers learners; educators are anchored to the UNESCO framework.
function lp21CoverageLabel(skill) {
  const mappings = state.frameworks.filter(
    (mapping) => mapping.skill_id === skill.id && mapping.framework === "Lehrplan 21"
  );
  if (!mappings.length) return null;
  // Most conservative reading when a skill ever gains several mappings: a gap
  // anywhere is a gap.
  return mappings.reduce(
    (worst, mapping) =>
      Number(mapping.coverage_score || 0) < Number(worst.coverage_score || 0) ? mapping : worst
  ).coverage_label;
}

// Each advanced filter as a named predicate, so the empty state can report
// which one emptied the list instead of only that it is empty.
const ADVANCED_FILTERS = [
  {
    key: "coverage",
    label: "Lehrplan 21",
    isActive: (value) => value !== "all",
    matches: (skill, value) => lp21CoverageLabel(skill) === value,
  },
  {
    key: "claims",
    label: "Min. Belege",
    isActive: (value) => Number(value) > 0,
    matches: (skill, value) =>
      Number((skill.score_context || {}).supporting_claims || 0) >= Number(value),
  },
  {
    key: "quality",
    label: "Min. Qualität je Aussage",
    isActive: (value) => Number(value) > 0,
    matches: (skill, value) =>
      Number((skill.score_context || {}).claim_quality || 0) >= Number(value),
  },
  {
    key: "trend",
    label: "Trend",
    isActive: (value) => value !== "all",
    matches: (skill, value) => skill.trend === value,
  },
];

// Combinable thresholds make dead ends common, and "Keine Treffer" alone does
// not say which of six controls is responsible. Each active filter is dropped
// in turn: if removing exactly one would bring results back, name it.
function emptyStateFor() {
  const empty = document.createElement("div");
  empty.className = "empty-state";
  const heading = document.createElement("h2");
  heading.textContent = "Keine Treffer";
  empty.append(heading);

  const active = activeAdvancedFilters();
  const culprits = active.filter((dropped) => {
    const rest = active.filter((filter) => filter.key !== dropped.key);
    return state.skills.some((skill) => rest.every((f) => f.matches(skill, f.value)));
  });

  const text = document.createElement("p");
  if (culprits.length) {
    const names = culprits.map((filter) => `„${filter.label}“`).join(" oder ");
    text.textContent =
      culprits.length === active.length && active.length === 1
        ? `Der Filter ${names} schliesst alles aus. Ohne ihn gäbe es wieder Treffer.`
        : `Die Kombination ist zu eng. ${names} zu lockern bringt wieder Treffer.`;
  } else {
    text.textContent = "Filter reduzieren oder Suchbegriff anpassen.";
  }
  empty.append(text);

  if (active.length) {
    const hint = document.createElement("p");
    hint.className = "field-hint";
    hint.textContent = `Aktiv unter „Erweiterte Filter“: ${active
      .map((filter) => filter.label)
      .join(", ")}.`;
    empty.append(hint);
  }
  return empty;
}

function activeAdvancedFilters() {
  const values = currentControlValues();
  return ADVANCED_FILTERS.filter((filter) => filter.isActive(values[filter.key])).map((filter) => ({
    ...filter,
    value: values[filter.key],
  }));
}

function skillMatchesAdvanced(skill) {
  return activeAdvancedFilters().every((filter) => filter.matches(skill, filter.value));
}

// The composite score multiplies evidence quality per claim by a breadth
// factor, so a thin-but-strong skill and a broad-but-weak one can land on the
// same number for opposite reasons. These orderings pull the two apart; the
// composite stays the default because it is the reviewed trust signal.
function sortValue(skill, mode) {
  const context = skill.score_context || {};
  if (mode === "quality") return Number(context.claim_quality || 0);
  if (mode === "claims") return Number(context.supporting_claims || 0);
  return Number(skill.evidence_score || 0);
}

function skillComparator(mode) {
  return (a, b) => {
    const delta = sortValue(b, mode) - sortValue(a, mode);
    // Ties fall back to the composite so the order stays stable and
    // reproducible rather than depending on file position.
    if (delta !== 0) return delta;
    return Number(b.evidence_score || 0) - Number(a.evidence_score || 0);
  };
}

function statusCount(status) {
  return status === "all" ? state.skills.length : state.skills.filter((skill) => skill.status === status).length;
}

// A stock tile counts what the catalogue vouches for: claims and sources that
// back an active skill. The captured total -- mostly unreviewed candidates from
// the weekly harvest -- stays visible as context, never as the headline.
function renderStockTile(valueEl, noteEl, stages) {
  valueEl.textContent = stages ? formatCount(stages.in_catalog) : "–";
  if (noteEl) {
    noteEl.textContent = stages ? `stützen aktive Skills · ${formatCount(stages.captured)} erfasst` : "";
  }
}

function renderMetrics() {
  const funnel = state.reviewFunnel;
  els.metricSkills.textContent = formatCount(state.skills.length);
  renderStockTile(els.metricClaims, els.metricClaimsNote, funnel && funnel.claims);
  renderStockTile(els.metricSources, els.metricSourcesNote, funnel && funnel.sources);
  els.metricCandidate.textContent = formatCount(statusCount("candidate"));
  for (const button of els.metricFilters) {
    const target = button.dataset.status;
    // "all" is the default, not a narrowing filter, so its tile never reads as
    // active; a shortcut that would yield zero results is disabled instead of
    // sending the user to an empty list.
    const active = target !== "all" && els.statusFilter.value === target;
    button.setAttribute("aria-pressed", String(active));
    button.disabled = statusCount(target) === 0;
  }
}

const COUNT_FORMAT = new Intl.NumberFormat("de-CH");

function formatCount(value) {
  return COUNT_FORMAT.format(Number(value || 0));
}

// Share of the previous stage, as a 0-1 fraction and as text. Small shares keep
// one decimal so 2.2 % does not round to a misleading "2 %" or "0 %".
function stageShare(part, whole) {
  if (!whole) return { fraction: 0, text: "–" };
  const percent = (part / whole) * 100;
  const digits = percent > 0 && percent < 10 ? 1 : 0;
  return { fraction: part / whole, text: `${percent.toFixed(digits)} %` };
}

// The review funnel is computed at build time (scripts/review_funnel.py) and
// covers the whole catalogue, so it ignores the filters below it on purpose:
// it answers "how much has a person checked", not "what does my filter show".
const FUNNEL_ROWS = [
  { key: "sources", label: "Quellen" },
  { key: "claims", label: "Aussagen" },
];

function funnelStep(label, value, { share, base, drop } = {}) {
  const item = document.createElement("li");
  item.className = "funnel-step";
  const name = document.createElement("span");
  name.className = "funnel-step-label";
  name.textContent = label;
  const number = document.createElement("strong");
  number.className = "funnel-step-value";
  number.textContent = formatCount(value);
  item.append(name, number);

  if (share) {
    // The meter only restates the caption next to it, so it stays out of the
    // accessibility tree; the caption carries the number.
    const meter = document.createElement("span");
    meter.className = "funnel-meter";
    meter.setAttribute("aria-hidden", "true");
    const fill = document.createElement("span");
    fill.style.width = `${share.fraction > 0 ? Math.max(share.fraction * 100, 1) : 0}%`;
    meter.append(fill);
    const caption = document.createElement("span");
    caption.className = "funnel-step-share";
    caption.textContent = `${share.text} ${base}`;
    item.append(meter, caption);
  } else {
    const caption = document.createElement("span");
    caption.className = "funnel-step-share";
    caption.textContent = "Ausgangsmenge";
    item.append(caption);
  }

  if (drop) {
    const note = document.createElement("span");
    note.className = "funnel-step-drop";
    note.textContent = drop;
    item.append(note);
  }
  return item;
}

function renderFunnel() {
  const target = els.reviewFunnel;
  const funnel = state.reviewFunnel;
  if (!target) return;
  target.replaceChildren();
  if (!funnel) {
    // An index built before the funnel existed: say so instead of leaving the
    // loading hint up for good.
    const note = document.createElement("p");
    note.className = "field-hint";
    note.textContent = "Für diesen Datenstand liegt kein Prüfstand vor.";
    target.append(note);
    return;
  }

  for (const row of FUNNEL_ROWS) {
    const stages = funnel[row.key];
    if (!stages) continue;
    const block = document.createElement("div");
    block.className = "funnel-row";
    const heading = document.createElement("h3");
    heading.className = "funnel-row-label";
    heading.textContent = row.label;

    const steps = document.createElement("ol");
    steps.className = "funnel-steps";
    steps.setAttribute("aria-label", `${row.label}: Stufen der Prüfung`);
    const unlinked = stages.accepted - stages.in_catalog;
    steps.append(
      funnelStep("erfasst", stages.captured),
      funnelStep("geprüft", stages.decided, {
        share: stageShare(stages.decided, stages.captured),
        base: "der erfassten",
        drop: stages.open ? `${formatCount(stages.open)} noch nicht geprüft` : "",
      }),
      funnelStep("angenommen", stages.accepted, {
        share: stageShare(stages.accepted, stages.decided),
        base: "der geprüften",
        drop: stages.rejected ? `${formatCount(stages.rejected)} abgelehnt` : "",
      }),
      funnelStep("tragen aktive Skills", stages.in_catalog, {
        share: stageShare(stages.in_catalog, stages.accepted),
        base: "der angenommenen",
        drop: unlinked > 0 ? `${formatCount(unlinked)} ohne aktiven Skill` : "",
      })
    );
    block.append(heading, steps);
    target.append(block);
  }

  const skills = funnel.skills || {};
  const result = document.createElement("div");
  result.className = "funnel-result";
  const value = document.createElement("strong");
  value.className = "funnel-result-value";
  value.textContent = formatCount(skills.active);
  const text = document.createElement("p");
  const label = document.createElement("span");
  label.className = "funnel-result-label";
  label.textContent = skills.active === 1 ? "aktiver Skill" : "aktive Skills";
  const detail = document.createElement("span");
  detail.className = "funnel-result-detail";
  const parts = [
    `gestützt auf ${formatCount(funnel.claims.in_catalog)} angenommene Aussagen ` +
      `aus ${formatCount(funnel.sources.in_catalog)} Quellen`,
  ];
  if (skills.candidate) parts.push(`${formatCount(skills.candidate)} Skill-Kandidaten in Prüfung`);
  if (skills.deprecated) parts.push(`${formatCount(skills.deprecated)} veraltet`);
  detail.textContent = parts.join(" · ");
  text.append(label, detail);
  result.append(value, text);
  target.append(result);
}

// On narrow screens the list lies below all filters, so typing changed nothing
// in view. The count sits next to the search field and leads to the list.
function updateShowResults(shown) {
  if (!els.showResults) return;
  els.showResults.hidden = !normalize(els.searchInput.value);
  els.showResults.textContent = shown ? `${shown} Treffer ansehen ↓` : "Keine Treffer ↓";
}

function showResults() {
  const target = els.skillList.querySelector(".skill-card") || els.skillList;
  target.focus({ preventScroll: true });
  els.skillList.closest(".skill-list").scrollIntoView({ behavior: prefersReducedMotion ? "auto" : "smooth", block: "start" });
}

function updateFilterSummary(shown) {
  updateShowResults(shown);
  if (!els.filterSummary) return;
  const total = state.skills.length;
  const active = activeFilterCount();
  if (!active) {
    els.filterSummary.textContent = `${total} Skills`;
    return;
  }
  const filterWord = active === 1 ? "Filter" : "Filter";
  els.filterSummary.textContent = `${shown} von ${total} Skills · ${active} ${filterWord} aktiv`;
}

// render() rebuilds the list, the matrix and the detail, so the control that was
// just activated no longer exists and focus would drop to <body>. Every
// selection therefore says where focus goes next: "card" (the rebuilt card) or
// "detail" (the detail heading, which also announces the new skill).
function selectSkill(id, { focus = "card", from = null } = {}) {
  const push = from && id !== state.selectedSkillId ? { opened: true } : null;
  if (push) rememberPosition({ scope: from, id });
  state.selectedSkillId = id;
  if (focus === "card") focusSelectedCard = true;
  render({ push });
  if (focus === "detail") focusDetail();
}

function focusDetail() {
  if (!els.detailPane) return;
  const heading = els.detailPane.querySelector("h2");
  if (heading) heading.focus({ preventScroll: true });
  els.detailPane.scrollIntoView({ behavior: prefersReducedMotion ? "auto" : "smooth", block: "start" });
}

// On narrow screens the detail sits far below the list; go there so the tap
// has a visible effect. Next to the list it is already in view.
function selectFromCard(id) {
  const stacked = window.matchMedia("(max-width: 920px)").matches;
  selectSkill(id, { focus: stacked ? "detail" : "card", from: "#skillList" });
}

// Back to where the skill was opened, or to the list when it was not opened
// here (first visit, shared link).
function leaveDetail() {
  if (window.history.state && window.history.state.opened) {
    window.history.back();
    return;
  }
  const card = els.skillList.querySelector(".skill-card.is-selected");
  if (!card) return;
  card.focus({ preventScroll: true });
  card.scrollIntoView({ behavior: prefersReducedMotion ? "auto" : "smooth", block: "center" });
}

// Arrow / Home / End move the selection through the visible skill cards, so the
// list is operable without a pointer. They browse, so they add no history.
function handleSkillListKeydown(event) {
  const keys = ["ArrowDown", "ArrowUp", "Home", "End"];
  if (!keys.includes(event.key)) return;
  const cards = [...els.skillList.querySelectorAll(".skill-card")];
  if (!cards.length) return;
  const current = cards.indexOf(document.activeElement);
  let next;
  if (event.key === "Home") next = 0;
  else if (event.key === "End") next = cards.length - 1;
  else if (current === -1) next = 0;
  else next = current + (event.key === "ArrowDown" ? 1 : -1);
  if (next < 0 || next >= cards.length) return;
  event.preventDefault();
  selectSkill(cards[next].dataset.skillId);
}

function renderSkillList() {
  const skills = filteredSkills();
  els.resultCount.textContent = String(skills.length);
  updateFilterSummary(skills.length);
  els.skillList.replaceChildren();

  if (!skills.length) {
    els.skillList.append(emptyStateFor());
    return;
  }

  if (!state.selectedSkillId || !skills.some((skill) => skill.id === state.selectedSkillId)) {
    state.selectedSkillId = skills[0].id;
  }

  let selectedButton = null;
  for (const skill of skills) {
    const selected = skill.id === state.selectedSkillId;
    const button = document.createElement("button");
    button.className = `skill-card ${selected ? "is-selected" : ""}`;
    button.type = "button";
    button.dataset.skillId = skill.id;
    button.setAttribute("aria-pressed", String(selected));
    button.addEventListener("click", () => selectFromCard(skill.id));
    if (selected) selectedButton = button;

    const title = document.createElement("h3");
    title.textContent = skillName(skill);
    const description = document.createElement("p");
    description.textContent = skillDefinition(skill);
    const meta = document.createElement("div");
    meta.className = "card-meta";
    meta.append(
      pill(statusLabel(skill.status), skill.status),
      pill(`Score ${scoreLabel(skill.evidence_score)}`, "score"),
      pill(skill.age_range),
      ...effectPill(skill)
    );

    button.append(title, description, meta);
    els.skillList.append(button);
  }

  // Restore focus onto the selected card after a re-render.
  if (focusSelectedCard && selectedButton) {
    selectedButton.focus({ preventScroll: true });
    selectedButton.scrollIntoView({ block: "nearest" });
  }
  focusSelectedCard = false;
}

// A single score cannot say whether a skill sits low because its evidence is
// weak or because the catalogue is still thin on it. This block separates the
// two and names the peer group the number should be read against; both are
// computed at build time in scripts/score_context.py.
function scoreContextBlock(skill) {
  const context = skill.score_context;
  if (!context || !context.supporting_claims) return null;

  const box = document.createElement("div");
  box.className = "score-context";

  const parts = document.createElement("div");
  parts.className = "score-context-parts";
  parts.append(
    scoreContextItem("Qualität je Aussage", scoreLabel(context.claim_quality)),
    scoreContextItem("Geprüfte Belege", String(context.supporting_claims)),
    scoreContextItem("Davon Wirkungsaussagen", String(context.effect_claims)),
    scoreContextItem("Breitenfaktor", `× ${scoreLabel(context.breadth_factor)}`)
  );
  box.append(parts);

  // The score does not say what is claimed. A skill can lead the list while
  // no claim behind it says that anything works.
  if (context.effect_note) {
    const effect = document.createElement("p");
    effect.className = "score-context-peer";
    effect.textContent = context.effect_note;
    box.append(effect);
  }

  const peer = document.createElement("p");
  peer.className = "score-context-peer";
  const median = context.peer_group_median === null ? "–" : scoreLabel(context.peer_group_median);
  // Educator and learner evidence come from different literatures, so the
  // comparison group is stated rather than left implicit.
  peer.textContent = context.rank
    ? `Vergleichsgruppe ${context.peer_group_label}: Rang ${context.rank} von ` +
      `${context.peer_group_size}${rankSpanText(context.rank_span)}. Median ${median}.`
    : `Vergleichsgruppe ${context.peer_group_label} (${context.peer_group_size} Skills, ` +
      `Median ${median}). ${context.rank_note || ""}`.trim();
  box.append(peer);

  if (context.note) {
    const note = document.createElement("p");
    note.className = "score-context-note";
    note.textContent = context.note;
    box.append(note);
  }
  return box;
}

// The weights behind the score are set, not measured. A rank that moves with
// them should not read like a measurement.
function rankSpanText(span) {
  if (!span) return "";
  const [best, worst] = span;
  return best === worst
    ? ", auch bei leicht anderer Gewichtung"
    : `, je nach Gewichtung ${best} bis ${worst}`;
}

function effectPill(skill) {
  const context = skill.score_context;
  if (!context || !context.supporting_claims) return [];
  return [pill(`Wirkungsaussagen: ${context.effect_claims} von ${context.supporting_claims}`)];
}

function scoreContextItem(label, value) {
  const item = document.createElement("div");
  item.className = "score-context-item";
  const key = document.createElement("span");
  key.className = "score-context-key";
  key.textContent = label;
  const val = document.createElement("strong");
  val.textContent = value;
  item.append(key, val);
  return item;
}

function pill(text, className = "") {
  const span = document.createElement("span");
  span.className = `pill ${className}`.trim();
  span.textContent = text;
  return span;
}

// German display labels for the raw enum codes stored in the data model. The
// stored values stay English (they are the schema vocabulary); only the
// DISPLAY translates, so a lay reader never sees "moderate - systematic_review".
// Unknown values fall through untranslated rather than hiding data.
const LABELS_DE = {
  // evidence_strength (claims)
  low: "schwache Evidenz",
  moderate: "mittlere Evidenz",
  strong: "starke Evidenz",
  high: "starke Evidenz",
  // evidence_type (claims)
  framework_synthesis: "Synthese von Rahmenwerken",
  policy_synthesis: "Synthese von Strategiepapieren",
  empirical_study: "Empirische Studie",
  systematic_review: "Systematisches Review",
  conceptual_review: "Konzeptionelle Übersicht",
  labor_market_forecast: "Arbeitsmarkt-Prognose",
  expert_consensus: "Experten-Konsens",
  // source_type (sources)
  framework: "Rahmenwerk",
  policy_report: "Strategiebericht",
  peer_reviewed_article: "Begutachteter Artikel",
  working_paper: "Arbeitspapier",
  book: "Buch",
  dataset: "Datensatz",
  web_resource: "Web-Ressource",
};

// Same words as the options of #trendFilter; a test keeps the two together.
const TREND_DE = {
  emerging: "aufkommend",
  growing: "wachsend",
  stable: "stabil",
  declining: "rückläufig",
};

// Quoted evidence stays in its source language, nearly always English, while
// the page is marked as German. Without lang a screen reader pronounces it as
// German. The records carry no language field, so German text is recognised by
// its function words.
const GERMAN_WORDS = /[äöüß]|\b(der|die|das|und|für|von|mit|ist|im|zu|bei|eine?)\b/i;

function setQuoted(element, text) {
  element.textContent = text;
  if (text && !GERMAN_WORDS.test(text)) element.lang = "en";
  return element;
}

function quoted(text, tag = "span") {
  return setQuoted(document.createElement(tag), text);
}

// Context claims (labour-market forecasts) are listed but carry no weight;
// build_site.py marks them from the rule in score_evidence.py.
function claimMetaText(claim) {
  const strength = claim.context_only
    ? "Kontext, zählt nicht im Score"
    : labelDe(claim.evidence_strength);
  const effect = claim.effect_claim ? "behauptet eine Wirkung - " : "";
  return `${strength} - ${labelDe(claim.evidence_type)} - ${effect}`;
}

// Extracted claims carry an anchor that repeats the whole sentence. It stands
// right above, so only the place is named.
function claimAnchor(claim) {
  const anchor = String(claim.text_anchor || "");
  if (anchor.includes(claim.statement)) {
    const sentence = anchor.match(/^abstract, sentences? (\d+(?:-\d+)?):/);
    if (sentence) return `Abstract, ${sentence[1].includes("-") ? "Sätze" : "Satz"} ${sentence[1]}`;
    if (anchor.startsWith("report excerpt:")) return "Auszug aus dem Bericht";
  }
  return quoted(anchor);
}

// The source sentence is the evidence. A German version (statement_de, reviewed
// by a person) goes first for reading, the original stays one click away.
function claimItem(claim, sourceMap, className = "") {
  const item = document.createElement("div");
  item.className = `claim ${className}`.trim();
  const meta = document.createElement("small");
  meta.append(claimMetaText(claim), claimAnchor(claim));
  item.append(...translated(claim.statement_de, claim.statement), meta, claimSources(claim, sourceMap));
  return item;
}

function translated(german, original) {
  if (!german) return [quoted(original, "p")];
  const text = document.createElement("p");
  text.textContent = german;
  const details = document.createElement("details");
  details.className = "original-text";
  const summary = document.createElement("summary");
  summary.textContent = "Originaltext anzeigen";
  details.append(summary, quoted(original, "p"));
  return [text, details];
}

function labelDe(value) {
  return LABELS_DE[value] || value;
}

// Editorial skill fields carry an optional German translation (name_de /
// definition_de, maintained at review time). The German UI prefers them and
// falls back to English so untranslated candidates stay fully readable.
function skillName(skill) {
  return skill.name_de || skill.name;
}

function skillDefinition(skill) {
  return skill.definition_de || skill.definition;
}

// mapping_strength shares tokens with evidence_strength ("strong"/"moderate")
// but means the fit between skill and framework, so it gets its own wording.
const MAPPING_STRENGTH_DE = {
  weak: "schwache Zuordnung",
  moderate: "mittlere Zuordnung",
  strong: "starke Zuordnung",
};

function mappingStrengthDe(value) {
  return MAPPING_STRENGTH_DE[value] || value;
}

// Data fields land in the DOM via textContent everywhere; these two helpers
// close the remaining holes. escapeHtml is for the few template-built blocks,
// setSafeHref refuses non-web URL schemes (javascript: etc.) so a hostile
// candidate URL can never become an executable link.
function escapeHtml(value) {
  const div = document.createElement("div");
  div.textContent = String(value ?? "");
  return div.innerHTML;
}

function setSafeHref(link, url) {
  const value = String(url || "").trim();
  if (/^(https?:|doi:)/i.test(value)) {
    link.href = value;
  }
}

function sourceLink(source) {
  const wrapper = document.createElement("div");
  wrapper.className = "source";
  const link = document.createElement("a");
  setSafeHref(link, source.url);
  link.target = "_blank";
  link.rel = "noreferrer";
  setQuoted(link, source.title);
  const meta = document.createElement("small");
  meta.textContent = `${source.publisher} - ${source.year ?? "Jahr unbekannt"} - ${labelDe(source.source_type)}`;
  wrapper.append(link, meta);
  return wrapper;
}

// The evidence path is only a path if each claim leads to its own source. The
// source panel lists them all, but does not say which claim rests on which.
function claimSources(claim, sourceMap) {
  const list = document.createElement("ul");
  list.className = "claim-sources";
  list.setAttribute("aria-label", "Quelle dieser Aussage");
  for (const id of claim.source_ids || []) {
    const source = sourceMap.get(id);
    if (!source) continue;
    const item = document.createElement("li");
    const link = document.createElement("a");
    setSafeHref(link, source.url);
    link.target = "_blank";
    link.rel = "noreferrer";
    setQuoted(link, source.title);
    item.append("Quelle: ", link, ` (${source.publisher}, ${source.year ?? "Jahr unbekannt"})`);
    list.append(item);
  }
  return list;
}

function renderLp21Comparison() {
  if (!state.loaded || !els.lp21TableBody || !els.lp21Radar) return;

  const skillMap = byId(state.skills);
  if (els.lp21SummaryNote) els.lp21SummaryNote.hidden = currentAudience() !== "educator";

  // Lehrplan 21 is a learner curriculum; the educator perspective is anchored to
  // the UNESCO AI Competency Framework for Teachers instead, so the LP21 view does
  // not apply when only educators are shown.
  if (currentAudience() === "educator") {
    // Not applicable, which is not the same as zero gaps.
    for (const tile of [els.lp21Average, els.lp21GapCount, els.lp21MappingCount]) tile.textContent = "–";
    if (els.lp21Scope) els.lp21Scope.textContent = "Perspektive Lehrende: kein Vergleich möglich.";
    els.lp21TableBody.replaceChildren();
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    cell.textContent = "Lehrplan 21 gilt für Lernende; Lehrende sind am UNESCO AI Competency Framework for Teachers verankert.";
    row.append(cell);
    els.lp21TableBody.append(row);
    renderLp21Matrix([], skillMap, cell.textContent);
    drawRadar([], skillMap);
    renderSignalSummary([]);
    return;
  }

  // The same selection as the list above, so no filter means two things.
  const selection = new Set(filteredSkills().map((skill) => skill.id));
  const mappings = lp21Mappings()
    .filter((mapping) => selection.has(mapping.skill_id))
    .sort((a, b) => Number(a.coverage_score || 0) - Number(b.coverage_score || 0));

  if (els.lp21Scope) {
    const outside = [...selection].filter((id) => !mappings.some((mapping) => mapping.skill_id === id)).length;
    els.lp21Scope.textContent =
      `Zeigt die Auswahl von oben: ${mappings.length} von ${selection.size} Skills` +
      (outside ? `, ${outside} ohne Lehrplan-21-Bezug.` : ".");
  }

  const average = mappings.length
    ? mappings.reduce((sum, mapping) => sum + Number(mapping.coverage_score || 0), 0) / mappings.length
    : 0;
  // Counted by the stored label: its thresholds live only in
  // scripts/common.py (lp21_coverage_label). A second cut-off here would make
  // this tile disagree with the labels shown in the matrix and the table.
  const gapCount = mappings.filter((mapping) => mapping.coverage_label === "Zukunftsluecke").length;
  els.lp21Average.textContent = mappings.length ? average.toFixed(2) : "–";
  els.lp21GapCount.textContent = String(gapCount);
  els.lp21MappingCount.textContent = String(mappings.length);

  els.lp21TableBody.replaceChildren();
  if (!mappings.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    cell.textContent = "Keine Skills mit Lehrplan-21-Bezug in dieser Auswahl.";
    row.append(cell);
    els.lp21TableBody.append(row);
    renderLp21Matrix([], skillMap, cell.textContent);
    drawRadar([], skillMap);
    renderSignalSummary([]);
    return;
  }

  for (const mapping of mappings) {
    const skill = skillMap.get(mapping.skill_id);
    const row = document.createElement("tr");
    const evidenceScore = Number(skill.evidence_score || 0);
    const coverageScore = Number(mapping.coverage_score || 0);
    const label = mapping.coverage_label;

    const skillCell = document.createElement("td");
    const skillNameEl = document.createElement("strong");
    skillNameEl.textContent = skillName(skill);
    const skillAge = document.createElement("small");
    skillAge.textContent = skill.age_range;
    skillCell.append(skillNameEl, document.createElement("br"), skillAge);

    const evidenceCell = document.createElement("td");
    evidenceCell.textContent = evidenceScore.toFixed(2);

    const coverageCell = document.createElement("td");
    coverageCell.innerHTML = `<strong>${coverageScore.toFixed(1)} / 3</strong><div class="coverage-bar"><span style="width: ${(coverageScore / 3) * 100}%"></span></div>`;

    const gapCell = document.createElement("td");
    gapCell.className = gapClass(label);
    const gapLabel = document.createElement("strong");
    gapLabel.textContent = coverageLabelText(label);
    const gapCycles = document.createElement("small");
    gapCycles.textContent = (mapping.cycles || []).join(", ");
    gapCell.append(gapLabel, document.createElement("br"), gapCycles);

    const curriculumCell = document.createElement("td");
    const link = document.createElement("a");
    setSafeHref(link, mapping.framework_url);
    link.target = "_blank";
    link.rel = "noreferrer";
    link.textContent = mapping.curriculum_area || mapping.framework;
    const competency = document.createElement("small");
    competency.textContent = mapping.competency;
    curriculumCell.append(link, competency);

    const pathCell = document.createElement("td");
    pathCell.textContent = mapping.evidence_path || mapping.rationale;

    row.append(skillCell, evidenceCell, coverageCell, gapCell, curriculumCell, pathCell);
    els.lp21TableBody.append(row);
  }

  renderLp21Matrix(mappings, skillMap);
  drawRadar(mappings, skillMap);
  renderSignalSummary(mappings);
}

// The matrix columns come from the cycle filter's own options, so a cycle the
// filter offers can never be missing from the matrix, or the other way round.
function lp21CycleColumns() {
  if (!els.lp21CycleFilter) return [];
  return [...els.lp21CycleFilter.options]
    .filter((option) => option.value !== "all")
    .map((option) => {
      const ages = option.textContent.match(/\(([^)]+)\)/);
      return { value: option.value, ages: ages ? ages[1] : "" };
    });
}

const SVG_NS = "http://www.w3.org/2000/svg";
const BUBBLE_SIZE = 30;
const BUBBLE_MAX_R = 13;

function svgEl(name, attributes) {
  const node = document.createElementNS(SVG_NS, name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

// Area, not radius, carries the score: a 2.8 must look twice a 1.4, not four
// times. The outer ring is the maximum 3, so each bubble reads as a fill level
// against a fixed reference rather than against its neighbours.
function coverageBubble(score) {
  const svg = svgEl("svg", {
    viewBox: `0 0 ${BUBBLE_SIZE} ${BUBBLE_SIZE}`,
    width: BUBBLE_SIZE,
    height: BUBBLE_SIZE,
    "aria-hidden": "true",
    focusable: "false",
  });
  const center = BUBBLE_SIZE / 2;
  const radius = BUBBLE_MAX_R * Math.sqrt(Math.min(Math.max(score, 0), 3) / 3);
  svg.append(
    svgEl("circle", { class: "matrix-bubble-ref", cx: center, cy: center, r: BUBBLE_MAX_R }),
    svgEl("circle", { class: "matrix-bubble", cx: center, cy: center, r: radius.toFixed(2) })
  );
  return svg;
}

function notAddressedMark() {
  const svg = svgEl("svg", {
    viewBox: `0 0 ${BUBBLE_SIZE} ${BUBBLE_SIZE}`,
    width: BUBBLE_SIZE,
    height: BUBBLE_SIZE,
    "aria-hidden": "true",
    focusable: "false",
  });
  const center = BUBBLE_SIZE / 2;
  svg.append(svgEl("line", { class: "matrix-dash", x1: center - 5, y1: center, x2: center + 5, y2: center }));
  return svg;
}

function hiddenText(text) {
  const span = document.createElement("span");
  span.className = "visually-hidden";
  span.textContent = text;
  return span;
}

function matrixMessageRow(text, columns) {
  const row = document.createElement("tr");
  const cell = document.createElement("td");
  cell.colSpan = columns;
  cell.className = "matrix-message";
  cell.textContent = text;
  row.append(cell);
  return row;
}

function renderLp21Matrix(mappings, skillMap, emptyText = "") {
  if (!els.lp21MatrixBody) return;
  const cycles = lp21CycleColumns();
  const columns = cycles.length + 3;

  const headRow = document.createElement("tr");
  const skillHead = document.createElement("th");
  skillHead.scope = "col";
  skillHead.textContent = "Future Skill";
  headRow.append(skillHead);
  for (const cycle of cycles) {
    const th = document.createElement("th");
    th.scope = "col";
    th.className = "matrix-cycle";
    if (state.selectedCycle === cycle.value) th.classList.add("is-active-cycle");
    const name = document.createElement("span");
    name.textContent = cycle.value;
    const ages = document.createElement("small");
    ages.textContent = cycle.ages;
    th.append(name, ages);
    headRow.append(th);
  }
  for (const label of ["Abdeckung", "Geprüfte Belege"]) {
    const th = document.createElement("th");
    th.scope = "col";
    th.textContent = label;
    headRow.append(th);
  }
  els.lp21MatrixHead.replaceChildren(headRow);
  els.lp21MatrixBody.replaceChildren();
  els.lp21MatrixFoot.replaceChildren();

  if (!mappings.length) {
    els.lp21MatrixBody.append(matrixMessageRow(emptyText, columns));
    return;
  }

  // One scale for every row and every cycle filter, so a bar keeps its length
  // when the filter changes instead of stretching to the new maximum.
  const claimCount = (skill) => Number((skill.score_context || {}).supporting_claims || 0);
  const maxClaims = Math.max(
    1,
    ...lp21Mappings()
      .map((mapping) => skillMap.get(mapping.skill_id))
      .filter(Boolean)
      .map(claimCount)
  );

  for (const mapping of mappings) {
    const skill = skillMap.get(mapping.skill_id);
    const score = Number(mapping.coverage_score || 0);
    const row = document.createElement("tr");
    if (skill.id === state.selectedSkillId) row.classList.add("is-selected");

    const nameCell = document.createElement("th");
    nameCell.scope = "row";
    const name = document.createElement("button");
    name.type = "button";
    name.className = "matrix-skill-link";
    name.dataset.skillId = skill.id;
    name.addEventListener("click", () => openSkillDetail(skill.id));
    name.textContent = skillName(skill);
    const age = document.createElement("small");
    age.textContent = `Alter ${skill.age_range}`;
    nameCell.append(name, age);
    row.append(nameCell);

    const covered = new Set(mapping.cycles || []);
    for (const cycle of cycles) {
      const cell = document.createElement("td");
      cell.className = "matrix-cycle";
      if (state.selectedCycle === cycle.value) cell.classList.add("is-active-cycle");
      if (covered.has(cycle.value)) {
        cell.append(coverageBubble(score), hiddenText(`adressiert, Abdeckung ${score.toFixed(1)} von 3`));
      } else {
        cell.append(notAddressedMark(), hiddenText("nicht adressiert"));
      }
      row.append(cell);
    }

    const coverageCell = document.createElement("td");
    coverageCell.className = "matrix-coverage";
    const value = document.createElement("strong");
    value.textContent = `${score.toFixed(1)} / 3`;
    const label = document.createElement("small");
    label.className = gapClass(mapping.coverage_label);
    label.textContent = coverageLabelText(mapping.coverage_label);
    coverageCell.append(value, label);
    row.append(coverageCell);

    const claimsCell = document.createElement("td");
    claimsCell.className = "matrix-claims";
    const count = claimCount(skill);
    const track = document.createElement("span");
    track.className = "matrix-claims-track";
    track.setAttribute("aria-hidden", "true");
    const bar = document.createElement("span");
    bar.style.width = `${(count / maxClaims) * 100}%`;
    track.append(bar);
    const number = document.createElement("strong");
    number.textContent = String(count);
    claimsCell.append(track, number);
    row.append(claimsCell);

    els.lp21MatrixBody.append(row);
  }

  const footRow = document.createElement("tr");
  const footHead = document.createElement("th");
  footHead.scope = "row";
  footHead.textContent = "Pro Zyklus";
  footRow.append(footHead);
  for (const cycle of cycles) {
    const inCycle = mappings.filter((mapping) => (mapping.cycles || []).includes(cycle.value));
    const cell = document.createElement("td");
    cell.className = "matrix-cycle";
    if (state.selectedCycle === cycle.value) cell.classList.add("is-active-cycle");
    const count = document.createElement("strong");
    count.textContent = `${inCycle.length} ${inCycle.length === 1 ? "Skill" : "Skills"}`;
    const average = document.createElement("small");
    average.textContent = inCycle.length
      ? `Ø ${(inCycle.reduce((sum, mapping) => sum + Number(mapping.coverage_score || 0), 0) / inCycle.length).toFixed(1)}`
      : "–";
    cell.append(count, average);
    footRow.append(cell);
  }
  const filler = document.createElement("td");
  filler.colSpan = 2;
  footRow.append(filler);
  els.lp21MatrixFoot.append(footRow);
}

function openSkillDetail(id) {
  selectSkill(id, { focus: "detail", from: "#lp21MatrixBody" });
}

function setLp21View(view) {
  state.lp21View = LP21_VIEWS.includes(view) ? view : LP21_VIEWS[0];
  for (const button of els.lp21ViewButtons) {
    button.setAttribute("aria-pressed", String(button.dataset.lp21View === state.lp21View));
  }
  if (els.lp21MatrixPanel) els.lp21MatrixPanel.hidden = state.lp21View !== "matrix";
  if (els.lp21RadarPanel) els.lp21RadarPanel.hidden = state.lp21View !== "radar";
}

function describeRadar(mappings, skillMap) {
  if (!mappings.length) {
    return "Netzdiagramm ohne Daten: keine Skills mit Lehrplan-21-Bezug in dieser Auswahl.";
  }
  const average =
    mappings.reduce((sum, mapping) => sum + Number(mapping.coverage_score || 0), 0) / mappings.length;
  const names = mappings
    .map((mapping) => skillName(skillMap.get(mapping.skill_id) || {}))
    .filter(Boolean)
    .join(", ");
  return `Netzdiagramm: Evidenz-Score gegen LP21-Abdeckung für ${mappings.length} Future Skills (${names}). Durchschnittliche LP21-Abdeckung ${average.toFixed(1)} von 3. Detaildaten in der Tabelle darunter.${describeSignalLayer(mappings)}`;
}

// ---------------------------------------------------------------------------
// Arbeitsmarkt-Signale: corridor layer. The rules (rank within each source,
// corridor only from two kinds of source, no value below the published top N)
// are applied in scripts/market_signals.py; the dashboard only draws the result.

const SIGNAL_TYPE_DE = { erwartung: "Erwartung", beobachtung: "Beobachtung" };

const SIGNAL_STATUS_DE = {
  korridor: "Korridor",
  eine_quelle: "Kein Korridor: nur eine Quellenart",
  nur_proxy: "Kein Korridor: nur Näherungen (Proxy)",
  keine_quelle: "Keine Arbeitsmarktquelle ordnet diesen Skill zu",
};

const MATCH_DE = { direkt: "direkte Entsprechung", teilweise: "teilweise Entsprechung", proxy: "Näherung (Proxy)" };

// Whether the layer is drawn, and the note shown instead when it is not. A
// selected cycle whose children enter the labour market after every expectation
// horizon gets no signal at all: projecting further would be invented.
function signalLayerState() {
  const signals = state.marketSignals;
  if (!state.signalLayer) return { visible: false, note: "" };
  if (!signals || !(signals.sources || []).length) {
    return { visible: false, note: "Für diesen Datenstand sind keine Arbeitsmarkt-Signale hinterlegt." };
  }
  const reach = (signals.cycles || {})[state.selectedCycle];
  if (reach && !reach.reached) {
    return {
      visible: false,
      note:
        `${state.selectedCycle}: Kein Arbeitsmarktsignal reicht so weit. Diese Kinder treten frühestens ` +
        `${reach.entry_year} in den Arbeitsmarkt ein, die Erwartungen der Quellen enden ${reach.horizon_end}.`,
    };
  }
  const notReached = Object.entries(signals.cycles || {})
    .filter(([, cycle]) => !cycle.reached)
    .map(([name]) => name);
  const horizonEnd = Object.values(signals.cycles || {}).map((cycle) => cycle.horizon_end)[0];
  const note = reach
    ? `${state.selectedCycle}: Eintritt in den Arbeitsmarkt ab ${reach.entry_year}, die Erwartungen reichen bis ${reach.horizon_end}.`
    : `Die Erwartungen reichen bis ${horizonEnd}.` +
      (notReached.length ? ` Für ${notReached.join(", ")} reicht kein Signal so weit; wählen Sie einen Zyklus für die genaue Einordnung.` : "");
  return { visible: true, note };
}

function skillSignal(skillId) {
  const signals = state.marketSignals;
  return (signals && signals.skills && signals.skills[skillId]) || { status: "keine_quelle", entries: [] };
}

function signalAxisNames(axesOrMappings, status) {
  const skillMap = byId(state.skills);
  return axesOrMappings
    .filter((mapping) => skillSignal(mapping.skill_id).status === status)
    .map((mapping) => skillName(skillMap.get(mapping.skill_id) || { name: mapping.skill_id }));
}

function describeSignalLayer(mappings) {
  const layer = signalLayerState();
  if (!state.signalLayer) return "";
  if (!layer.visible) return ` Arbeitsmarkt-Signale: ${layer.note}`;
  const corridor = signalAxisNames(mappings, "korridor");
  return ` Arbeitsmarkt-Korridor auf ${corridor.length} von ${mappings.length} Achsen${corridor.length ? ` (${corridor.join(", ")})` : ""}; die übrigen haben nur eine Quellenart, nur Näherungen oder keine Quelle.`;
}

function setSignalLayer(on) {
  state.signalLayer = Boolean(on);
  if (els.signalLayerToggle) els.signalLayerToggle.setAttribute("aria-pressed", String(state.signalLayer));
  for (const item of els.signalLegend) item.hidden = !state.signalLayer;
}

function renderSignalSummary(mappings) {
  const box = els.signalSummary;
  if (!box) return;
  const layer = signalLayerState();
  // The legend explains marks; with the layer suppressed (or no axes) there are none.
  for (const item of els.signalLegend) item.hidden = !(layer.visible && mappings.length);
  if (!state.signalLayer || !mappings.length) {
    box.hidden = true;
    box.replaceChildren();
    return;
  }
  const parts = [`<p class="signal-note">${escapeHtml(layer.note)}</p>`];
  if (layer.visible) {
    const groups = [
      ["korridor", "Korridor aus zwei Quellenarten"],
      ["eine_quelle", "Nur eine Quellenart"],
      ["nur_proxy", "Nur Näherungen"],
      ["keine_quelle", "Keine Quelle"],
    ];
    const rows = groups
      .map(([status, label]) => [label, signalAxisNames(mappings, status)])
      .filter(([, names]) => names.length)
      .map(([label, names]) => `<li><strong>${escapeHtml(label)}:</strong> ${escapeHtml(names.join(", "))}</li>`);
    parts.push(`<ul>${rows.join("")}</ul>`);
  }
  const sources = (state.marketSignals && state.marketSignals.sources) || [];
  if (sources.length) {
    const list = sources.map((source) => {
      const kind = SIGNAL_TYPE_DE[source.signal_type] || source.signal_type;
      return (
        `<li><a href="${escapeHtml(source.url)}" target="_blank" rel="noreferrer">${escapeHtml(source.short_label)}</a> · ` +
        `${escapeHtml(kind)} ${source.horizon.from}–${source.horizon.to} · ${escapeHtml(source.region)}` +
        `<small>${escapeHtml(source.measure)}</small></li>`
      );
    });
    parts.push(`<ul>${list.join("")}</ul>`);
  }
  parts.push(
    "<small>Position 0–3 = Rang innerhalb der jeweiligen Quelle, nicht vergleichbar mit Evidenz oder LP21-Abdeckung. " +
      "Die Signale fliessen in keinen Score ein. " +
      '<a href="https://github.com/malkreide/future-skills-evidence-graph/blob/main/docs/arbeitsmarkt-signale-methodik.md" target="_blank" rel="noreferrer">Methodik und Grenzen →</a></small>',
  );
  box.innerHTML = parts.join("");
  box.hidden = false;
}

function signalTooltipBlock(axis) {
  const signal = axis.signal;
  const head =
    signal.status === "korridor"
      ? `Arbeitsmarkt-Korridor ${signal.low.toFixed(2)}–${signal.high.toFixed(2)} / 3`
      : SIGNAL_STATUS_DE[signal.status] || signal.status;
  const covered = new Set(signal.entries.map((entry) => entry.source_id));
  const lines = signal.entries.map((entry) => {
    const kind = SIGNAL_TYPE_DE[entry.signal_type] || entry.signal_type;
    const page = entry.page ? `, S. ${entry.page}` : "";
    const corridor = entry.in_corridor ? "" : " · nicht im Korridor";
    return (
      `<li><strong>${escapeHtml(entry.source_label)}</strong> (${escapeHtml(kind)}): ${escapeHtml(entry.raw_label)}${page}` +
      `<small>${escapeHtml(entry.item_label)} – ${escapeHtml(MATCH_DE[entry.match] || entry.match)}${corridor}</small></li>`
    );
  });
  for (const source of (state.marketSignals && state.marketSignals.sources) || []) {
    if (!covered.has(source.id)) {
      lines.push(`<li><strong>${escapeHtml(source.short_label)}</strong>: keine Entsprechung in der Taxonomie</li>`);
    }
  }
  return `<div class="rt-signal"><span class="rt-signal-head">${escapeHtml(head)}</span><ul>${lines.join("")}</ul></div>`;
}

// Geometry + data for the currently drawn radar, kept so pointer events can
// hit-test axes and repaint with a highlight without recomputing from scratch.
let radarState = null;

function drawRadar(mappings, skillMap) {
  const canvas = els.lp21Radar;
  const colors = themeColors();
  canvas.setAttribute("aria-label", describeRadar(mappings, skillMap));
  // A hidden canvas measures 0 x 0; drawing it would size the bitmap from the
  // stale attribute values. It is drawn when the view switches back instead.
  if (els.lp21RadarPanel && els.lp21RadarPanel.hidden) {
    radarState = null;
    hideRadarTooltip();
    return;
  }
  const context = canvas.getContext("2d");
  const rect = canvas.getBoundingClientRect();
  const width = Math.max(320, Math.floor(rect.width || canvas.width));
  const height = Math.max(320, Math.floor(rect.height || canvas.height));
  const dpr = window.devicePixelRatio || 1;

  canvas.width = width * dpr;
  canvas.height = height * dpr;

  hideRadarTooltip();

  // Two axes make a line, one a dot: neither can be read as a web.
  if (mappings.length < 3) {
    radarState = null;
    context.setTransform(dpr, 0, 0, dpr, 0, 0);
    context.clearRect(0, 0, width, height);
    context.fillStyle = colors.muted;
    context.font = "14px sans-serif";
    context.textAlign = "center";
    const lines = mappings.length
      ? ["Das Netz braucht mindestens drei Skills.", "Die Matrix zeigt auch kleine Auswahlen."]
      : ["Keine Daten für diese Auswahl"];
    lines.forEach((line, i) => context.fillText(line, width / 2, height / 2 + i * 20));
    return;
  }

  const maxValue = 3;
  const center = { x: width / 2, y: height / 2 + 6 };
  const radius = Math.min(width, height) * 0.3;

  const axes = mappings.map((mapping, index) => {
    const skill = skillMap.get(mapping.skill_id);
    const angle = (Math.PI * 2 * index) / mappings.length - Math.PI / 2;
    const cos = Math.cos(angle);
    const sin = Math.sin(angle);
    const evidenceScore = Number(skill.evidence_score || 0);
    const coverageScore = Number(mapping.coverage_score || 0);
    const evidenceR = (Math.min(evidenceScore * maxValue, maxValue) / maxValue) * radius;
    const coverageR = (Math.min(coverageScore, maxValue) / maxValue) * radius;
    const signal = skillSignal(mapping.skill_id);
    const at = (value) => {
      const r = (Math.min(Number(value), maxValue) / maxValue) * radius;
      return { x: center.x + cos * r, y: center.y + sin * r };
    };
    return {
      index,
      angle,
      cos,
      sin,
      skill,
      mapping,
      evidenceScore,
      coverageScore,
      lines: wrapLabel(skillName(skill)),
      axisEnd: { x: center.x + cos * radius, y: center.y + sin * radius },
      labelAnchor: { x: center.x + cos * (radius + 16), y: center.y + sin * (radius + 16) },
      evidencePoint: { x: center.x + cos * evidenceR, y: center.y + sin * evidenceR },
      lp21Point: { x: center.x + cos * coverageR, y: center.y + sin * coverageR },
      signal,
      signalLow: signal.status === "korridor" ? at(signal.low) : null,
      signalHigh: signal.status === "korridor" ? at(signal.high) : null,
    };
  });

  const signalVisible = signalLayerState().visible;
  radarState = { canvas, context, dpr, width, height, center, radius, maxValue, colors, axes, signalVisible, hovered: null };
  paintRadar();
}

function fillRadarPolygon(context, points, stroke, fill, lineWidth) {
  context.beginPath();
  points.forEach((point, index) => (index ? context.lineTo(point.x, point.y) : context.moveTo(point.x, point.y)));
  context.closePath();
  context.fillStyle = fill;
  context.strokeStyle = stroke;
  context.lineWidth = lineWidth;
  context.fill();
  context.stroke();
}

function drawRadarMarker(context, point, color, hot, colors) {
  context.beginPath();
  context.arc(point.x, point.y, hot ? 6 : 3.2, 0, Math.PI * 2);
  context.fillStyle = color;
  context.fill();
  if (hot) {
    context.lineWidth = 2;
    context.strokeStyle = colors.surface;
    context.stroke();
  }
}

function drawRadarLabel(context, axis, center, colors, hot) {
  const lineHeight = 13;
  context.font = hot ? "700 12px Inter, sans-serif" : "11px Inter, sans-serif";
  context.fillStyle = hot ? colors.text : colors.muted;
  context.textAlign =
    axis.labelAnchor.x < center.x - 14 ? "right" : axis.labelAnchor.x > center.x + 14 ? "left" : "center";
  context.textBaseline = "middle";
  const startY = axis.labelAnchor.y - ((axis.lines.length - 1) / 2) * lineHeight;
  axis.lines.forEach((line, i) => context.fillText(line, axis.labelAnchor.x, startY + i * lineHeight));
}

function paintRadar() {
  const state = radarState;
  if (!state) return;
  const { context, dpr, width, height, center, radius, maxValue, colors, axes, hovered } = state;

  context.setTransform(dpr, 0, 0, dpr, 0, 0);
  context.clearRect(0, 0, width, height);

  // Concentric grid rings.
  context.lineWidth = 1;
  for (let level = 1; level <= maxValue; level += 1) {
    context.beginPath();
    axes.forEach((axis, i) => {
      const r = (level / maxValue) * radius;
      const x = center.x + axis.cos * r;
      const y = center.y + axis.sin * r;
      i ? context.lineTo(x, y) : context.moveTo(x, y);
    });
    context.closePath();
    context.strokeStyle = colors.line;
    context.stroke();
  }

  // Spokes + written-out labels; the hovered axis is emphasised.
  axes.forEach((axis) => {
    const hot = axis.index === hovered;
    context.beginPath();
    context.moveTo(center.x, center.y);
    context.lineTo(axis.axisEnd.x, axis.axisEnd.y);
    context.strokeStyle = hot ? colors.text : colors.line;
    context.lineWidth = hot ? 2 : 1;
    context.stroke();
    drawRadarLabel(context, axis, center, colors, hot);
  });

  fillRadarPolygon(context, axes.map((a) => a.evidencePoint), colors.evidence, withAlpha(colors.evidence, 0.16), 2);
  fillRadarPolygon(context, axes.map((a) => a.lp21Point), colors.lp21, withAlpha(colors.lp21, 0.2), 2);

  if (state.signalVisible) paintSignalLayer(context, state);

  axes.forEach((axis) => {
    const hot = axis.index === hovered;
    drawRadarMarker(context, axis.lp21Point, colors.lp21, hot, colors);
    drawRadarMarker(context, axis.evidencePoint, colors.evidence, hot, colors);
  });
}

// The corridor is drawn per spoke, never as a closed polygon: a polygon would
// have to interpolate across axes without a corridor and invent values there.
// Axes with a signal but no corridor get an open dotted ring at the spoke's
// end -- the same place on every axis, so it marks status, not a value.
function paintSignalLayer(context, state) {
  const { axes, colors, hovered } = state;
  context.save();
  context.lineCap = "round";
  axes.forEach((axis) => {
    const hot = axis.index === hovered;
    if (axis.signal.status === "korridor") {
      context.beginPath();
      context.moveTo(axis.signalLow.x, axis.signalLow.y);
      context.lineTo(axis.signalHigh.x, axis.signalHigh.y);
      context.strokeStyle = withAlpha(colors.signal, hot ? 0.75 : 0.55);
      context.lineWidth = hot ? 10 : 7;
      context.stroke();
      for (const point of [axis.signalLow, axis.signalHigh]) {
        context.beginPath();
        context.moveTo(point.x - axis.sin * 6, point.y + axis.cos * 6);
        context.lineTo(point.x + axis.sin * 6, point.y - axis.cos * 6);
        context.strokeStyle = colors.signal;
        context.lineWidth = 2;
        context.stroke();
      }
    } else if (axis.signal.entries.length) {
      context.beginPath();
      context.setLineDash([2, 2]);
      context.arc(axis.axisEnd.x, axis.axisEnd.y, hot ? 6 : 4.5, 0, Math.PI * 2);
      context.strokeStyle = colors.signal;
      context.lineWidth = 1.5;
      context.stroke();
      context.setLineDash([]);
    }
  });
  context.restore();
}

function nearestRadarAxis(px, py) {
  const state = radarState;
  if (!state) return null;
  const dx = px - state.center.x;
  const dy = py - state.center.y;
  if (Math.hypot(dx, dy) > state.radius * 1.4) return null;
  const angle = Math.atan2(dy, dx);
  let best = null;
  let bestDelta = Infinity;
  for (const axis of state.axes) {
    const delta = Math.abs(Math.atan2(Math.sin(angle - axis.angle), Math.cos(angle - axis.angle)));
    if (delta < bestDelta) {
      bestDelta = delta;
      best = axis.index;
    }
  }
  return best;
}

function handleRadarMove(event) {
  const state = radarState;
  if (!state) return;
  const rect = state.canvas.getBoundingClientRect();
  const idx = nearestRadarAxis(event.clientX - rect.left, event.clientY - rect.top);
  const changed = idx !== state.hovered;
  if (changed) {
    state.hovered = idx;
    paintRadar();
  }
  if (idx == null) {
    state.canvas.style.cursor = "default";
    hideRadarTooltip();
    return;
  }
  state.canvas.style.cursor = "pointer";
  // Rebuild the tooltip content only when the skill changes; reposition always.
  if (changed) showRadarTooltip(state.axes[idx]);
  positionRadarTooltip(event);
}

function handleRadarLeave() {
  const state = radarState;
  if (state && state.hovered != null) {
    state.hovered = null;
    paintRadar();
  }
  hideRadarTooltip();
}

function showRadarTooltip(axis) {
  const tooltip = els.radarTooltip;
  if (!tooltip) return;
  const cycles = (axis.mapping.cycles || []).join(", ") || "–";
  const area = axis.mapping.curriculum_area || axis.mapping.framework || "–";
  tooltip.innerHTML =
    `<strong>${escapeHtml(skillName(axis.skill))}</strong>` +
    `<span class="rt-sub">${escapeHtml(axis.skill.short_label)} · Alter ${escapeHtml(axis.skill.age_range)}</span>` +
    "<dl>" +
    `<div><dt>Evidenz-Score</dt><dd class="rt-evidence">${axis.evidenceScore.toFixed(2)} / 1</dd></div>` +
    `<div><dt>LP21-Abdeckung</dt><dd class="rt-coverage">${axis.coverageScore.toFixed(1)} / 3</dd></div>` +
    `<div><dt>Einschätzung</dt><dd>${escapeHtml(coverageLabelText(axis.mapping.coverage_label))}</dd></div>` +
    `<div><dt>Zyklen</dt><dd>${escapeHtml(cycles)}</dd></div>` +
    `<div><dt>LP21-Bezug</dt><dd>${escapeHtml(area)}</dd></div>` +
    "</dl>" +
    (radarState && radarState.signalVisible ? signalTooltipBlock(axis) : "");
  tooltip.classList.toggle("has-signal", Boolean(radarState && radarState.signalVisible));
  tooltip.classList.add("is-visible");
  tooltip.setAttribute("aria-hidden", "false");
}

function positionRadarTooltip(event) {
  const tooltip = els.radarTooltip;
  const stage = tooltip.parentElement;
  const stageRect = stage.getBoundingClientRect();
  const width = tooltip.offsetWidth;
  const height = tooltip.offsetHeight;
  let left = event.clientX - stageRect.left + 16;
  let top = event.clientY - stageRect.top + 16;
  if (left + width > stageRect.width) left = event.clientX - stageRect.left - width - 16;
  if (left < 4) left = 4;
  if (top + height > stageRect.height) top = Math.max(4, stageRect.height - height - 4);
  tooltip.style.left = `${left}px`;
  tooltip.style.top = `${top}px`;
}

function hideRadarTooltip() {
  const tooltip = els.radarTooltip;
  if (!tooltip) return;
  tooltip.classList.remove("is-visible");
  tooltip.setAttribute("aria-hidden", "true");
}

function renderDetail() {
  const sourceMap = byId(state.sources);
  const claimMap = byId(state.claims);
  const skill = state.skills.find((item) => item.id === state.selectedSkillId);

  if (!skill) {
    els.detailPane.innerHTML = "<div class=\"empty-state\"><h2>Kein Skill ausgewählt</h2></div>";
    return;
  }

  const claims = (skill.supporting_claim_ids || []).map((id) => claimMap.get(id)).filter(Boolean);
  const contradictingClaims = (skill.contradicting_claim_ids || []).map((id) => claimMap.get(id)).filter(Boolean);
  const mappingIds = new Set(skill.framework_mapping_ids || []);
  const mappings = state.frameworks.filter((mapping) => mapping.skill_id === skill.id || mappingIds.has(mapping.id));
  const sources = [
    ...new Map(
      [...claims, ...contradictingClaims]
        .flatMap((claim) => claim.source_ids || [])
        .map((id) => sourceMap.get(id))
        .filter(Boolean)
        .map((source) => [source.id, source])
    ).values(),
  ];

  els.detailPane.replaceChildren();

  const header = document.createElement("header");
  header.className = "detail-header";
  const title = document.createElement("h2");
  title.textContent = skillName(skill);
  title.tabIndex = -1; // focus target after a selection, see selectSkill
  const definition = document.createElement("p");
  definition.className = "definition";
  setQuoted(definition, skillDefinition(skill));
  const tags = document.createElement("div");
  tags.className = "tag-row";
  // The English fields are the canonical reviewed text; when a German
  // translation is shown, keep the original visible for transparency.
  let original = null;
  if (skill.definition_de) {
    original = document.createElement("p");
    original.className = "definition-original";
    original.append("Original (EN): ", quoted(`${skill.name} — ${skill.definition}`));
  }
  tags.append(
    pill(statusLabel(skill.status), skill.status),
    pill(`Evidenz ${scoreLabel(skill.evidence_score)}`, "score"),
    pill(`Alter ${skill.age_range}`),
    pill(`Trend ${TREND_DE[skill.trend] || skill.trend}`)
  );
  // The score is meaningless to a lay reader without its derivation; explain
  // it where it is shown instead of only in the docs.
  const scoreInfo = document.createElement("details");
  scoreInfo.className = "score-info";
  const scoreSummary = document.createElement("summary");
  scoreSummary.textContent = "Wie entsteht der Evidenz-Score?";
  const scoreText = document.createElement("p");
  scoreText.textContent =
    "Jede geprüfte Aussage erhält einen Wert aus Quellenqualität (60 %) und Belegstärke (40 %). " +
    "Der Skill-Score ist der Mittelwert der stützenden Aussagen, leicht erhöht bei mehreren " +
    "unabhängigen Belegen (Breite) und gesenkt bei Gegenbelegen. Er ist reproduzierbar berechnet, " +
    "kein redaktionelles Urteil. Er sagt nicht, was belegt ist: Auch ein Rahmenwerk, das eine " +
    "Kompetenz definiert, zählt als Beleg. «Wirkungsaussagen» zählt deshalb separat, wie viele Belege " +
    "sagen, dass etwas eine Veränderung verursacht. Das muss nicht Unterricht in dieser Kompetenz sein.";
  const scoreLink = document.createElement("a");
  scoreLink.href = "https://github.com/malkreide/future-skills-evidence-graph/blob/main/docs/erklaerung-fuer-laien.md";
  scoreLink.target = "_blank";
  scoreLink.rel = "noreferrer";
  scoreLink.textContent = "Ausführliche Erklärung für Laien →";
  scoreInfo.append(scoreSummary, scoreText, scoreLink);
  const contextBlock = scoreContextBlock(skill);
  const back = document.createElement("button");
  back.type = "button";
  back.className = "ghost-button detail-back";
  back.textContent = "← Zurück zur Übersicht";
  back.addEventListener("click", leaveDetail);
  header.append(
    back,
    title,
    definition,
    ...(original ? [original] : []),
    tags,
    ...(contextBlock ? [contextBlock] : []),
    scoreInfo
  );

  const grid = document.createElement("div");
  grid.className = "detail-grid";

  const evidencePanel = document.createElement("section");
  evidencePanel.className = "panel";
  evidencePanel.innerHTML = "<h3>Evidenzpfad</h3>";
  for (const claim of claims) evidencePanel.append(claimItem(claim, sourceMap));
  if (contradictingClaims.length) {
    const heading = document.createElement("h3");
    heading.textContent = "Gegenbelege";
    evidencePanel.append(heading);
    for (const claim of contradictingClaims) {
      evidencePanel.append(claimItem(claim, sourceMap, "claim-contradicting"));
    }
  }

  const side = document.createElement("div");
  const uncertainty = document.createElement("section");
  uncertainty.className = "panel";
  uncertainty.innerHTML = "<h3>Unsicherheit</h3>";
  uncertainty.append(
    ...translated(skill.uncertainty_de, skill.uncertainty || "Für diesen Skill ist keine Unsicherheit dokumentiert.")
  );

  const mappingPanel = document.createElement("section");
  mappingPanel.className = "panel";
  mappingPanel.innerHTML = "<h3>Bezug zu Rahmenwerken</h3>";
  for (const mapping of mappings) {
    const item = document.createElement("div");
    item.className = "source";
    const name = document.createElement("a");
    setSafeHref(name, mapping.framework_url);
    name.target = "_blank";
    name.rel = "noreferrer";
    name.textContent = mapping.framework;
    const meta = document.createElement("small");
    meta.append(`${mappingStrengthDe(mapping.mapping_strength)} - `, quoted(mapping.competency));
    if (mapping.coverage_score) meta.append(` - LP21 ${Number(mapping.coverage_score).toFixed(1)} / 3`);
    item.append(name, meta);
    mappingPanel.append(item);
  }

  const sourcePanel = document.createElement("section");
  sourcePanel.className = "panel";
  sourcePanel.innerHTML = "<h3>Quellen</h3>";
  for (const source of sources) {
    sourcePanel.append(sourceLink(source));
  }

  const changePanel = document.createElement("section");
  changePanel.className = "panel";
  // A technical log, written by scripts: available, but not in the way.
  const changes = skill.change_log || [];
  const changeDetails = document.createElement("details");
  changeDetails.className = "change-log";
  const changeSummary = document.createElement("summary");
  changeSummary.textContent = `Änderungsprotokoll (${changes.length}, technisch, auf Englisch)`;
  changeDetails.append(changeSummary);
  changePanel.append(changeDetails);
  for (const change of changes) {
    const item = document.createElement("div");
    item.className = "change";
    const text = document.createElement("p");
    setQuoted(text, change.change);
    const meta = document.createElement("small");
    meta.append(`${change.date} - `, quoted(change.reason));
    item.append(text, meta);
    changeDetails.append(item);
  }

  side.append(uncertainty, mappingPanel, sourcePanel, changePanel);
  grid.append(evidencePanel, side);
  els.detailPane.append(header, grid);
}

function render({ push = null } = {}) {
  if (!state.loaded) return;
  const score = scoreLabel(els.scoreFilter.value);
  els.scoreValue.textContent = score;
  els.scoreFilter.setAttribute("aria-valuetext", `Mindestens ${score} Evidenz`);
  if (els.qualityFilter && els.qualityValue) {
    const quality = scoreLabel(els.qualityFilter.value);
    els.qualityValue.textContent = quality;
    els.qualityFilter.setAttribute("aria-valuetext", `Mindestens ${quality} Qualität je Aussage`);
  }
  if (els.lp21CoverageFilter) {
    // Lehrplan 21 covers learners only, so the control cannot narrow anything
    // in the educator view -- same reasoning as the cycles below.
    els.lp21CoverageFilter.disabled = currentAudience() === "educator";
  }
  state.selectedCycle = selectedCycle();
  if (els.lp21CycleFilter) els.lp21CycleFilter.disabled = currentAudience() === "educator";
  updateFilterControls();
  renderMetrics();
  renderFunnel();
  // After the list: the list settles which skill is selected and which are
  // visible, and the matrix marks and links exactly those.
  renderSkillList();
  renderLp21Comparison();
  renderDetail();
  syncStateToUrl({ push });
  els.detailPane.classList.toggle("is-opened", Boolean(window.history.state && window.history.state.opened));
}

function debounce(fn, delay) {
  let handle;
  return (...args) => {
    clearTimeout(handle);
    handle = setTimeout(() => fn(...args), delay);
  };
}

// Typing filters the whole list, so debounce it to avoid re-rendering on every
// keystroke; the other controls fire discrete changes and update immediately.
// A new search shows its best match in the detail instead of keeping a skill
// that merely still matches.
const debouncedSearch = debounce(() => {
  const [best] = normalize(els.searchInput.value) && state.loaded ? filteredSkills() : [];
  if (best) state.selectedSkillId = best.id;
  render();
}, 200);
els.searchInput.addEventListener("input", debouncedSearch);
if (els.showResults) els.showResults.addEventListener("click", showResults);
for (const control of [
  els.statusFilter,
  els.audienceFilter,
  els.scoreFilter,
  els.sortFilter,
  els.lp21CoverageFilter,
  els.claimCountFilter,
  els.qualityFilter,
  els.trendFilter,
  els.lp21CycleFilter,
]) {
  if (control) control.addEventListener("input", () => render());
}

if (els.resetFilters) els.resetFilters.addEventListener("click", resetFilters);

els.skillList.addEventListener("keydown", handleSkillListKeydown);

// Metric shortcuts jump the status filter. Clicking an already-active shortcut
// clears it back to "all", so the tiles toggle.
for (const button of els.metricFilters) {
  button.addEventListener("click", () => {
    const target = button.dataset.status;
    els.statusFilter.value = els.statusFilter.value === target ? "all" : target;
    render();
  });
}

if (els.themeToggle) {
  // Reflect the theme applied by the pre-paint script, then toggle on click.
  setTheme(document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light");
  els.themeToggle.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    setTheme(next);
    renderLp21Comparison();
  });
}

for (const button of els.lp21ViewButtons) {
  button.addEventListener("click", () => {
    setLp21View(button.dataset.lp21View);
    renderLp21Comparison();
    syncStateToUrl();
  });
}

if (els.signalLayerToggle) {
  els.signalLayerToggle.addEventListener("click", () => {
    setSignalLayer(!state.signalLayer);
    renderLp21Comparison();
    syncStateToUrl();
  });
}

if (els.lp21Radar) {
  els.lp21Radar.addEventListener("mousemove", handleRadarMove);
  els.lp21Radar.addEventListener("mouseleave", handleRadarLeave);
  // Touch: a tap selects the nearest skill and shows its context.
  els.lp21Radar.addEventListener("click", handleRadarMove);
}

window.addEventListener("popstate", handlePopState);
window.addEventListener("resize", () => renderLp21Comparison());

applyStateFromUrl();
setLp21View(state.lp21View);
setSignalLayer(state.signalLayer);

function showLoadError(failed) {
  if (els.loadError) els.loadError.hidden = !failed;
  if (!failed) return;
  // Every place that would otherwise keep saying "loading" says what is true.
  const missing = "Keine Angaben, weil der Katalog nicht geladen werden konnte.";
  for (const target of [els.reviewFunnel, els.skillList]) {
    const note = document.createElement("p");
    note.className = "field-hint";
    note.textContent = missing;
    if (target) target.replaceChildren(note);
  }
  els.detailPane.innerHTML = `<div class="empty-state"><h2>Kein Skill geladen</h2><p>${missing}</p></div>`;
  if (els.lp21Scope) els.lp21Scope.textContent = missing;
  if (els.lp21Radar) els.lp21Radar.setAttribute("aria-label", missing);
}

function start() {
  if (els.retryLoad) els.retryLoad.disabled = true;
  return loadData()
    .then((payload) => {
      state.sources = payload.sources || [];
      state.claims = payload.claims || [];
      state.skills = payload.skills || [];
      state.frameworks = payload.frameworks || [];
      state.reviewFunnel = payload.review_funnel || null;
      state.marketSignals = payload.market_signals || null;
      state.loaded = true;
      invalidateSearchIndex();
      showLoadError(false);
      render();
      return true;
    })
    .catch((error) => {
      console.error(error);
      state.loaded = false;
      showLoadError(true);
      return false;
    })
    .finally(() => {
      if (els.retryLoad) els.retryLoad.disabled = false;
    });
}

if (els.retryLoad) {
  els.retryLoad.addEventListener("click", async () => {
    const loaded = await start();
    // The button is gone after success and was disabled meanwhile; either way
    // focus must not be lost.
    (loaded ? els.searchInput : els.retryLoad).focus();
  });
}

start();
