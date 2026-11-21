const ICON = {
  volume: `<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10v4h3.5L12 18V6L7.5 10H4z"/><path d="M16 9.2a3.2 3.2 0 0 1 0 5.6"/></svg>`,
  copy: `<svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="8" y="8" width="10" height="12" rx="1.5"/><path d="M6 16H5.5A1.5 1.5 0 0 1 4 14.5v-10A1.5 1.5 0 0 1 5.5 3h7A1.5 1.5 0 0 1 14 4.5V6"/></svg>`,
  swap: `<svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M7 7h11l-3-3"/><path d="M17 17H6l3 3"/></svg>`,
  bookmark: `<svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M7 4.5h10a1 1 0 0 1 1 1V20l-6-3.4L6 20V5.5a1 1 0 0 1 1-1z"/></svg>`,
  share: `<svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="6" cy="12" r="2"/><circle cx="17" cy="7" r="2"/><circle cx="17" cy="17" r="2"/><path d="M8 11.2l7-3.2M8 12.8l7 3.2"/></svg>`,
};

const input = document.getElementById("q");
const indexEl = document.getElementById("index");
const stageEl = document.getElementById("stage");
const railEl = document.getElementById("rail");
const toastEl = document.getElementById("toast");

const LANGS = {
  de: { name: "德漢字典", foreign: "德文", sub: "Deutsch · 中文", seal: "德", speech: "de-DE", html: "de" },
  fr: { name: "法漢字典", foreign: "法文", sub: "Français · 中文", seal: "法", speech: "fr-FR", html: "fr" },
  es: { name: "西漢字典", foreign: "西班牙文", sub: "Español · 中文", seal: "西", speech: "es-ES", html: "es" },
  ko: { name: "韓漢字典", foreign: "韓文", sub: "한국어 · 中文", seal: "韓", speech: "ko-KR", html: "ko" },
  ja: { name: "日漢字典", foreign: "日文", sub: "日本語 · 中文", seal: "日", speech: "ja-JP", html: "ja" },
};

function initialLang() {
  const fromUrl = new URLSearchParams(location.search).get("lang");
  if (LANGS[fromUrl]) return fromUrl;
  const saved = localStorage.getItem("dict-lang");
  return LANGS[saved] ? saved : "de";
}

const state = {
  lang: initialLang(),
  tab: "search",
  results: null,
  entry: null,
  current: null,
  bookmarks: [],
  history: [],
  notes: {},
  meta: null,
};

function langInfo() {
  return LANGS[state.lang] || LANGS.de;
}

function withLang(url) {
  const join = url.includes("?") ? "&" : "?";
  return `${url}${join}lang=${encodeURIComponent(state.lang)}`;
}

function storeKey(name) {
  return `dict-${state.lang}-${name}`;
}

let seq = 0;
let urlDirty = location.search.length > 0;
let timer = 0;
let composing = false;
let toastTimer = 0;
let speakingBtn = null;
let photos = [];

function loadJSON(key, fallback = []) {
  try {
    const value = JSON.parse(localStorage.getItem(key) || "");
    return value ?? fallback;
  } catch {
    return fallback;
  }
}

function saveJSON(key, value) {
  localStorage.setItem(key, JSON.stringify(value));
}

function loadScoped(name, fallback) {
  const raw = localStorage.getItem(storeKey(name));
  if (raw) {
    try {
      return JSON.parse(raw);
    } catch {
      /* use the fallback below */
    }
  }
  if (state.lang === "de") {
    const legacy = { bookmarks: "dezh-bookmarks", history: "dezh-history", notes: "dezh-notes" }[name];
    const old = legacy ? localStorage.getItem(legacy) : null;
    if (old) {
      try {
        return JSON.parse(old);
      } catch {
        /* use the fallback below */
      }
    }
  }
  return fallback;
}

function loadStores() {
  state.bookmarks = loadScoped("bookmarks", []);
  state.history = loadScoped("history", []);
  state.notes = loadScoped("notes", {});
}

function applyChrome() {
  const info = langInfo();
  document.querySelector(".brand-name").textContent = info.name;
  document.querySelector(".brand-sub").textContent = info.sub;
  document.querySelector(".seal").textContent = info.seal;
  const hint = `搜尋${info.foreign}、中文或拼音`;
  input.placeholder = hint;
  const label = document.querySelector("label[for='q']");
  if (label) label.textContent = hint;
  for (const button of document.querySelectorAll(".langs [data-lang]")) {
    button.setAttribute("aria-pressed", button.dataset.lang === state.lang ? "true" : "false");
  }
  localStorage.setItem("dict-lang", state.lang);
  if (!state.entry) document.title = info.name;
}

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[char]));
}

function num(value) {
  return Number(value || 0).toLocaleString("zh-Hant");
}

async function api(url) {
  const response = await fetch(url);
  if (!response.ok) {
    const error = new Error("request failed");
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function zhOf(traditional, simplified) {
  return traditional || simplified || "";
}

function zhLang() {
  return "zh-TW";
}

function showPy(pinyin) {
  if (!pinyin || /[\u3400-\u9fff]/.test(pinyin)) return "";
  return pinyin;
}

function previewLine(preview) {
  return (preview || []).map((item) => zhOf(item.t, item.s)).filter(Boolean).join("、");
}

function displayTitle(entry) {
  if (!entry) return langInfo().name;
  if (entry.kind === "web") return entry.title || entry.query || langInfo().name;
  return entry.kind === "de" ? entry.title : zhOf(entry.traditional, entry.simplified);
}

function bookmarkId(entry) {
  if (entry.kind === "web") return `web:${entry.title || entry.query || ""}`;
  return entry.kind === "de" ? `de:${entry.key}` : `zh:${entry.id}`;
}

function isSaved(entry) {
  return state.bookmarks.some((item) => item.id === bookmarkId(entry));
}

function snapshot(entry) {
  if (entry.kind === "web") {
    const extract = entry.explanations?.[0]?.extract || entry.explanations?.[0]?.meanings?.[0] || "";
    return { kind: "web", q: entry.title, de: extract.slice(0, 80) };
  }
  if (entry.kind === "de") {
    const first = entry.groups?.[0]?.items?.[0];
    return {
      kind: "de",
      key: entry.key,
      q: entry.title,
      traditional: first?.traditional || "",
      simplified: first?.simplified || "",
      pinyin: first?.pinyin || "",
      de: entry.title,
    };
  }
  const gloss = entry.groups?.[0]?.items?.[0]?.parts?.map((part) => part.text).slice(0, 3).join(" · ") || "";
  return {
    kind: "zh",
    id: entry.id,
    q: zhOf(entry.traditional, entry.simplified),
    traditional: entry.traditional,
    simplified: entry.simplified,
    pinyin: entry.pinyin,
    de: gloss,
  };
}

function remember(entry) {
  const item = { id: bookmarkId(entry), ...snapshot(entry) };
  state.history = [item, ...state.history.filter((saved) => saved.id !== item.id)].slice(0, 24);
  saveJSON(storeKey("history"), state.history);
}

function captureNote() {
  const field = document.querySelector("textarea.note");
  if (!field || !state.entry) return;
  const id = bookmarkId(state.entry);
  state.notes[id] = field.value;
  saveJSON(storeKey("notes"), state.notes);
}

function writeUrl(path, push) {
  const url = new URL(path, location.origin);
  if (state.lang !== "de") url.searchParams.set("lang", state.lang);
  else url.searchParams.delete("lang");
  const next = url.pathname + url.search;
  const here = location.pathname + location.search;
  if (here === next) return;
  if (push || !urlDirty) history.pushState(null, "", next);
  else history.replaceState(null, "", next);
  urlDirty = next !== "/" && next !== `/?lang=${state.lang}`;
}

function toast(message) {
  toastEl.textContent = message;
  toastEl.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.remove("show"), 1600);
}

function toggleClear() {
  document.getElementById("clear").hidden = input.value.length === 0;
}

function updateScriptButtons() {
  document.getElementById("saved-btn").setAttribute("aria-pressed", state.tab === "saved" ? "true" : "false");
}

function markAll(text, needle) {
  if (!text) return "";
  if (!needle) return esc(text);
  const source = String(text);
  const lower = source.toLowerCase();
  const target = String(needle).toLowerCase();
  if (!target || !lower.includes(target)) return esc(source);
  let html = "";
  let index = 0;
  while (index < source.length) {
    const found = lower.indexOf(target, index);
    if (found < 0) {
      html += esc(source.slice(index));
      break;
    }
    html += esc(source.slice(index, found));
    html += `<mark>${esc(source.slice(found, found + needle.length))}</mark>`;
    index = found + needle.length;
  }
  return html;
}

function markGerman(text, needle) {
  if (!text || !needle) return esc(text);
  const safe = needle.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const pattern = new RegExp(`(^|[^A-Za-zÄÖÜäöüß])(${safe})(?![A-Za-zÄÖÜäöüß])`, "gi");
  let html = "";
  let last = 0;
  for (const match of text.matchAll(pattern)) {
    const start = match.index + match[1].length;
    html += esc(text.slice(last, start));
    html += `<mark>${esc(match[2])}</mark>`;
    last = start + match[2].length;
  }
  return html + esc(text.slice(last));
}

function speak(text, lang, button) {
  if (!text || !window.speechSynthesis) {
    toast("這個瀏覽器沒有語音合成");
    return;
  }
  const same = speakingBtn === button && button?.classList.contains("is-speaking");
  window.speechSynthesis.cancel();
  if (speakingBtn) speakingBtn.classList.remove("is-speaking");
  speakingBtn = null;
  if (same) return;
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = lang || "de-DE";
  utterance.rate = lang && lang.startsWith("zh") ? 0.92 : 0.96;
  if (button) {
    button.classList.add("is-speaking");
    speakingBtn = button;
    utterance.onend = () => button.classList.remove("is-speaking");
    utterance.onerror = () => button.classList.remove("is-speaking");
  }
  window.speechSynthesis.speak(utterance);
}

function plainText(entry) {
  const lines = [];
  if (entry.kind === "web") {
    lines.push(entry.title);
    for (const item of entry.explanations || []) {
      lines.push("", item.source, item.title);
      if (item.description) lines.push(item.description);
      for (const meaning of item.meanings || []) lines.push(`- ${meaning}`);
      if (item.extract) lines.push(item.extract);
    }
    return lines.join("\n").replace(/\n{3,}/g, "\n\n").trim();
  }
  if (entry.kind === "de") {
    lines.push(entry.title);
    if (entry.syllables && entry.syllables !== entry.title) lines.push(entry.syllables);
    for (const group of entry.groups || []) {
      lines.push("", group.pos.zh);
      group.items.forEach((item, index) => {
        lines.push(`${index + 1}. ${zhOf(item.traditional, item.simplified)}  ${item.pinyin}`);
      });
    }
  } else {
    lines.push(zhOf(entry.traditional, entry.simplified), entry.pinyin);
    for (const group of entry.groups || []) {
      lines.push("", group.pos.zh);
      group.items.forEach((item, index) => {
        lines.push(`${index + 1}. ${item.parts.map((part) => part.text).join(", ")}`);
      });
    }
  }
  if (entry.examples?.length) {
    lines.push("", "例句");
    for (const example of entry.examples) {
      const chinese = zhOf(example.traditional, example.simplified);
      if (chinese) lines.push(chinese);
      if (showPy(example.pinyin)) lines.push(example.pinyin);
      lines.push(example.german);
    }
  }
  return lines.join("\n").replace(/\n{3,}/g, "\n\n").trim();
}

async function copyText(text, message = "已複製") {
  try {
    await navigator.clipboard.writeText(text);
    toast(message);
  } catch {
    toast("無法複製");
  }
}

function adopt(entry, { doRemember = false } = {}) {
  captureNote();
  state.entry = entry;
  state.current = entry.kind === "de"
    ? { kind: "de", key: entry.key }
    : entry.kind === "web"
      ? { kind: "web", q: entry.title }
      : { kind: "zh", id: entry.id };
  document.title = `${displayTitle(entry)} · ${langInfo().name}`;
  if (doRemember) remember(entry);
  renderIndex();
  renderStage();
  renderRail();
  stageEl.scrollTop = 0;
  document.querySelector("#index .hit.is-current")?.scrollIntoView({ block: "nearest" });
  if (entry.kind === "web") paintImages(entry.images || []);
  else loadImages(imageQuery(entry), seq);
  if (!entry.examples?.length) loadExamples(imageQuery(entry), exampleSide(entry), seq);
}

function imageQuery(entry) {
  if (entry.kind === "zh") return zhOf(entry.traditional, entry.simplified);
  return entry.title || entry.query || "";
}

async function showWeb(query, token, { remember = false } = {}) {
  state.entry = null;
  state.current = { kind: "web", q: query };
  document.title = `${query} · ${langInfo().name}`;
  renderIndex();
  stageEl.innerHTML = `<div class="welcome"><p class="kicker"><span>線上釋義</span><span class="en">Web</span></p><h1 class="welcome-title">${esc(query)}</h1><p class="lede">詞庫沒有這個字，正在從線上搜尋解釋與圖片。</p></div>`;
  renderRail();
  try {
    const data = await api(withLang(`/api/web?q=${encodeURIComponent(query)}`));
    if (token !== seq) return;
    adopt({
      kind: "web",
      title: data.query || query,
      query: data.query || query,
      explanations: data.explanations || [],
      images: data.images || [],
    }, { doRemember: remember });
  } catch {
    if (token !== seq) return;
    stageEl.innerHTML = `<div class="welcome"><p class="kicker"><span>線上釋義</span></p><h1 class="welcome-title">${esc(query)}</h1><p class="lede">線上搜尋沒有回應。請稍後再查一次。</p></div>`;
  }
}

async function runSearch(query, { push = false, preferId = null } = {}) {
  const token = ++seq;
  query = query.trim();
  if (!query) {
    showHome();
    return;
  }
  state.tab = "search";
  writeUrl(preferId ? `/?id=${preferId}` : `/?q=${encodeURIComponent(query)}`, push);
  let results;
  try {
    results = await api(withLang(`/api/search?q=${encodeURIComponent(query)}`));
  } catch {
    if (token !== seq) return;
    stageEl.innerHTML = `<div class="welcome"><h1 class="welcome-title">無法查閱</h1><p class="lede">詞庫沒有回應。請確認字典已啟動。</p></div>`;
    return;
  }
  if (token !== seq) return;
  state.results = results;
  renderIndex({ resetScroll: true });
  const choice = preferId
    ? { kind: "zh", id: preferId }
    : results.lemmas?.[0]
      ? { kind: "de", q: results.lemmas[0].lemma }
      : (results.entries?.[0] || results.pinyin?.[0] || results.fulltext?.[0])
        ? { kind: "zh", id: (results.entries?.[0] || results.pinyin?.[0] || results.fulltext?.[0]).id }
        : null;
  if (!choice) {
    await showWeb(query, token, { remember: push });
    return;
  }
  try {
    const entry = choice.kind === "de"
      ? await api(withLang(`/api/lemma?q=${encodeURIComponent(choice.q)}`))
      : await api(withLang(`/api/entry?id=${choice.id}`));
    if (token !== seq) return;
    const exact = choice.kind === "de"
      ? results.lemmas?.some((item) => item.exact && item.lemma === entry.title)
      : [...(results.entries || []), ...(results.pinyin || [])].some((item) => item.exact && item.id === entry.id);
    adopt(entry, { doRemember: push || exact || Boolean(preferId) });
  } catch {
    if (token !== seq) return;
    await showWeb(query, token, { remember: push });
  }
}

async function openHit(hit, { push = false } = {}) {
  const token = ++seq;
  clearTimeout(timer);
  const kind = hit.dataset.kind;
  const query = hit.dataset.q || "";
  const id = Number(hit.dataset.id || 0);
  writeUrl(kind === "zh" ? `/?id=${id}` : `/?q=${encodeURIComponent(query)}`, push);
  if (kind === "web") {
    showWeb(query, token, { remember: push });
    return;
  }
  try {
    const entry = kind === "zh"
      ? await api(withLang(`/api/entry?id=${id}`))
      : await api(withLang(`/api/lemma?q=${encodeURIComponent(query)}`));
    if (token !== seq) return;
    adopt(entry, { doRemember: push });
  } catch {
    if (token !== seq) return;
    toast("找不到這個詞條");
  }
}

function showHome({ fromPop = false } = {}) {
  captureNote();
  seq += 1;
  clearTimeout(timer);
  state.entry = null;
  state.results = null;
  state.current = null;
  state.tab = "search";
  const home = state.lang === "de" ? "/" : `/?lang=${state.lang}`;
  if (!fromPop && location.pathname + location.search !== home) history.pushState(null, "", home);
  urlDirty = false;
  document.title = langInfo().name;
  renderIndex({ resetScroll: true });
  renderStage();
  renderRail();
}

function scheduleSearch() {
  clearTimeout(timer);
  const query = input.value.trim();
  if (!query) {
    showHome();
    return;
  }
  timer = setTimeout(() => runSearch(query), 180);
}

function currentClass(kind, key, id) {
  if (!state.current || state.current.kind !== kind) return "";
  if (kind === "de") return state.current.key === key ? "is-current" : "";
  return Number(state.current.id) === Number(id) ? "is-current" : "";
}

function renderLemmaHit(item) {
  return `<button type="button" class="hit ${currentClass("de", item.key)}" data-act="hit" data-kind="de" data-q="${esc(item.lemma)}" data-key="${esc(item.key)}">
    <span class="hit-top"><span class="hit-word" lang="${langInfo().html}">${esc(item.lemma)}</span><span class="hit-pos">${esc(item.pos.zh)}</span></span>
    <span class="hit-sub">${esc(previewLine(item.preview))}</span>
  </button>`;
}

function renderEntryHit(item) {
  const title = zhOf(item.traditional, item.simplified);
  return `<button type="button" class="hit ${currentClass("zh", "", item.id)}" data-act="hit" data-kind="zh" data-id="${item.id}" data-q="${esc(title)}">
    <span class="hit-word zh">${esc(title)}</span>
    <span class="hit-py">${esc(item.pinyin)}</span>
    <span class="hit-sub" lang="${langInfo().html}">${esc(item.gloss)}</span>
  </button>`;
}

function renderStored(item, act) {
  if (item.kind === "web") {
    return `<button type="button" class="hit" data-act="${act}" data-kind="web" data-q="${esc(item.q || "")}">
      <span class="hit-word">${esc(item.q || "")}</span>
      <span class="hit-sub">${esc(item.de || "線上解釋")}</span>
    </button>`;
  }
  const title = item.kind === "de" ? (item.de || item.q) : zhOf(item.traditional, item.simplified);
  const sub = item.kind === "de" ? (previewText(item) || item.pinyin) : (item.de || item.pinyin || "");
  const wordClass = item.kind === "de" ? "" : " zh";
  const attrs = item.kind === "zh"
    ? `data-kind="zh" data-id="${item.id}" data-q="${esc(title)}"`
    : `data-kind="de" data-q="${esc(item.q || item.de || "")}"`;
  return `<button type="button" class="hit" data-act="${act}" ${attrs}>
    <span class="hit-word${wordClass}" ${item.kind === "de" ? `lang="${langInfo().html}"` : ""}>${esc(title)}</span>
    <span class="hit-sub">${esc(sub)}</span>
  </button>`;
}

function previewText(item) {
  return zhOf(item.traditional, item.simplified);
}

function renderIndex({ resetScroll = false } = {}) {
  const previous = indexEl.scrollTop;
  const savedCount = state.bookmarks.length;
  const tabs = `<div class="index-tabs">
    <button type="button" data-act="tab" data-tab="search" aria-pressed="${state.tab === "search" ? "true" : "false"}">查閱</button>
    <button type="button" data-act="tab" data-tab="saved" aria-pressed="${state.tab === "saved" ? "true" : "false"}">收藏${savedCount ? ` ${savedCount}` : ""}</button>
  </div>`;
  let body = "";
  if (state.tab === "saved") {
    body = state.bookmarks.length
      ? state.bookmarks.map((item) => renderStored(item, "search")).join("")
      : `<div class="saved-empty">還沒有收藏。打開詞條後，可以按「收藏」留在這台瀏覽器。</div>`;
  } else if (state.results) {
    const sections = [
      [langInfo().foreign, (state.results.lemmas || []).map(renderLemmaHit).join("")],
      ["中文", (state.results.entries || []).map(renderEntryHit).join("")],
      ["拼音", (state.results.pinyin || []).map(renderEntryHit).join("")],
      ["詞條內文", (state.results.fulltext || []).map(renderEntryHit).join("")],
    ].filter(([, html]) => html);
    if (sections.length) {
      body = sections.map(([label, html]) => `<p class="index-label">${label}</p>${html}`).join("");
    } else if (state.current?.kind === "web") {
      body = `<p class="index-label">線上</p><button type="button" class="hit is-current" data-act="hit" data-kind="web" data-q="${esc(state.results.query)}"><span class="hit-word">${esc(state.results.query)}</span><span class="hit-sub">線上解釋與圖片</span></button>`;
    } else {
      body = `<div class="index-empty"><p>找不到「<strong>${esc(state.results.query)}</strong>」</p><p>正在改從線上搜尋。</p></div>`;
    }
  } else if (state.history.length) {
    body = `<p class="index-label">最近查閱</p>${state.history.map((item) => renderStored(item, "search")).join("")}`;
  } else {
    body = `<div class="saved-empty">輸入${langInfo().foreign}、中文或拼音開始查閱。</div>`;
  }
  indexEl.innerHTML = tabs + body;
  indexEl.scrollTop = resetScroll ? 0 : previous;
  updateScriptButtons();
}

function sectionTitle(zh, en) {
  return `<h2 class="section-title"><span>${zh}</span><span class="en">${en}</span></h2>`;
}

function speakButton(text, lang, label) {
  return `<button type="button" class="speak" data-act="speak" data-lang="${esc(lang)}" data-text="${esc(text)}" aria-label="${esc(label)}">${ICON.volume}</button>`;
}

function tagsHtml(item) {
  const tags = [];
  if (item.unverified) tags.push(`<span class="tag warn">未審訂</span>`);
  for (const domain of item.domains || []) tags.push(`<span class="tag">${esc(domain)}</span>`);
  for (const note of item.notes || []) tags.push(`<span class="tag mute">${esc(note)}</span>`);
  return tags.length ? `<div class="tags">${tags.join("")}</div>` : "";
}

function glossHtml(parts) {
  return parts.map((part, index) => {
    const separator = index ? `<span class="sep">·</span>` : "";
    const body = part.key
      ? `<button type="button" class="linkish" data-act="open-lemma" data-q="${esc(part.text)}">${esc(part.text)}</button>`
      : `<span>${esc(part.text)}</span>`;
    return separator + body;
  }).join("");
}

function germanSense(entry, item, number) {
  const word = zhOf(item.traditional, item.simplified);
  const long = [...word].length > 14 ? " long" : "";
  const rest = (item.parts || []).filter((part) => part.key !== entry.key);
  const line = [];
  const blocks = [];
  for (const part of rest) {
    if (part.text.length > 64) blocks.push(part.text);
    else line.push(part);
  }
  return `<div class="sense">
    <span class="sense-no">${number}</span>
    <div>
      <button type="button" class="sense-zh${long}" data-act="open-entry" data-id="${item.entryId}" data-q="${esc(word)}">${esc(word)}</button>
      <p class="sense-py">${esc(item.syllables || item.pinyin)}</p>
      ${line.length ? `<p class="sense-extra"><span>其他說法</span>${glossHtml(line)}</p>` : ""}
      ${blocks.map((text) => `<p class="explain">${esc(text)}</p>`).join("")}
      ${tagsHtml(item)}
    </div>
    ${speakButton(word, zhLang(), `朗讀 ${word}`)}
  </div>`;
}

function chineseSense(item, number) {
  const speech = item.parts.map((part) => part.text).join(". ");
  return `<div class="sense">
    <span class="sense-no">${number}</span>
    <div>
      <p class="gloss-line" lang="${langInfo().html}">${glossHtml(item.parts)}</p>
      ${tagsHtml(item)}
    </div>
    ${speech ? speakButton(speech, langInfo().speech, `朗讀 ${speech}`) : "<span></span>"}
  </div>`;
}

function examplesHtml(entry, note = "") {
  if (!entry.examples?.length) return "";
  const blocks = entry.examples.map((example) => {
    const chinese = zhOf(example.traditional, example.simplified);
    const mark = example.markTraditional;
    const pinyin = showPy(example.pinyin);
    const german = example.markGerman ? markGerman(example.german, example.markGerman) : esc(example.german);
    return `<figure class="example">
      <blockquote>
        ${chinese ? `<p class="example-zh">${markAll(chinese, mark || "")}</p>` : ""}
        ${pinyin ? `<p class="example-py">${esc(pinyin)}</p>` : ""}
        <p class="example-de" lang="${langInfo().html}">${german}</p>
      </blockquote>
      <div class="example-audio">
        ${chinese ? speakButton(chinese, zhLang(), "朗讀例句中文") : ""}
        ${speakButton(example.german, langInfo().speech, `朗讀例句${langInfo().foreign}`)}
      </div>
    </figure>`;
  }).join("");
  return `${sectionTitle("例句", "Examples")}${note}${blocks}`;
}

function exampleSide(entry) {
  const query = imageQuery(entry);
  if (entry.kind === "zh") return "zh";
  if (entry.kind === "web" && /^[\u3400-\u9fff]+$/.test(query) && state.lang !== "ja") return "zh";
  return "foreign";
}

function examplesBlock(entry) {
  if (entry.examples?.length) return examplesHtml(entry);
  const query = imageQuery(entry);
  if (!query) return "";
  return `<div id="example-slot" data-q="${esc(query)}" data-side="${exampleSide(entry)}">${sectionTitle("例句", "Examples")}<p class="more">正在搜尋例句…</p></div>`;
}

function toolbar(entry) {
  const on = isSaved(entry);
  const swap = entry.kind === "web" ? "" : `<button type="button" class="tool" data-act="swap">${ICON.swap}<span>對調</span></button>`;
  return `<div class="toolbar" role="toolbar" aria-label="詞條動作">
    <button type="button" class="tool" data-act="copy">${ICON.copy}<span>複製</span></button>
    ${swap}
    <button type="button" class="tool tool-save${on ? " is-on" : ""}" data-act="save" aria-pressed="${on ? "true" : "false"}">${ICON.bookmark}<span>收藏</span></button>
    <button type="button" class="tool" data-act="share">${ICON.share}<span>分享</span></button>
  </div>`;
}

function entryHead(title, kickerHtml, pronHtml, htmlLang) {
  const wordClass = htmlLang === "zh-Hant" ? "zh" : "lex";
  return `<header class="entry-head">
    <div>
      ${kickerHtml || ""}
      <h1 class="hw ${wordClass}" lang="${htmlLang || "zh-Hant"}">${esc(title)}</h1>
      ${pronHtml || ""}
    </div>
    <button type="button" class="lead-photo" id="lead-photo" hidden data-act="open-photo" data-index="0" aria-label="查看圖片"><img alt="" referrerpolicy="no-referrer"></button>
  </header>`;
}

function photosHtml(query) {
  return `${sectionTitle("圖片", "Images")}
    <p class="photo-note">從線上搜尋，圖片不存入字典。</p>
    <div class="photo-grid" id="image-grid" data-q="${esc(query)}"><p class="more">正在從線上搜尋圖片…</p></div>`;
}

function paintImages(images) {
  const grid = document.getElementById("image-grid");
  const lead = document.getElementById("lead-photo");
  photos = images || [];
  if (!grid) return;
  if (!photos.length) {
    grid.innerHTML = `<p class="more">線上沒有找到圖片。</p>`;
    if (lead) lead.hidden = true;
    return;
  }
  grid.innerHTML = photos.map((image, index) => {
    const credit = [image.source, image.license].filter(Boolean).join(" · ");
    return `<button type="button" class="photo-card" data-act="open-photo" data-index="${index}">
      <img src="${esc(image.thumb)}" alt="${esc(image.title || "線上圖片")}" loading="lazy" referrerpolicy="no-referrer">
      <span>${esc(credit || image.title || "")}</span>
    </button>`;
  }).join("");
  if (lead) {
    lead.hidden = false;
    const image = lead.querySelector("img");
    image.src = photos[0].thumb;
    image.alt = photos[0].title || "線上圖片";
  }
}

async function loadExamples(query, side, token) {
  const slot = document.getElementById("example-slot");
  if (!slot || slot.dataset.q !== query) return;
  const chineseQuery = side === "zh";
  try {
    const data = await api(withLang(`/api/examples?q=${encodeURIComponent(query)}&side=${encodeURIComponent(side)}`));
    if (token !== seq) return;
    const current = document.getElementById("example-slot");
    if (!current || current.dataset.q !== query) return;
    const examples = (data.examples || []).map((example) => ({
      ...example,
      markGerman: chineseQuery ? "" : query,
      markTraditional: chineseQuery ? query : "",
    }));
    if (!examples.length) {
      current.innerHTML = `${sectionTitle("例句", "Examples")}<p class="more">線上沒有找到這個字的例句。</p>`;
      return;
    }
    const note = `<p class="photo-note">例句來自 <a href="https://tatoeba.org" target="_blank" rel="noreferrer">Tatoeba</a>，授權 CC BY 2.0 FR，不存入字典。</p>`;
    current.innerHTML = examplesHtml({ examples }, note);
  } catch {
    if (token !== seq) return;
    const current = document.getElementById("example-slot");
    if (current && current.dataset.q === query) {
      current.innerHTML = `${sectionTitle("例句", "Examples")}<p class="more">例句暫時搜尋不到。</p>`;
    }
  }
}

async function loadImages(query, token) {
  const grid = document.getElementById("image-grid");
  if (!grid || grid.dataset.q !== query) return;
  try {
    const data = await api(withLang(`/api/images?q=${encodeURIComponent(query)}`));
    if (token !== seq) return;
    const current = document.getElementById("image-grid");
    if (!current || current.dataset.q !== query) return;
    paintImages(data.images || []);
  } catch {
    if (token !== seq) return;
    const current = document.getElementById("image-grid");
    if (current && current.dataset.q === query) current.innerHTML = `<p class="more">線上圖片暫時搜尋不到。</p>`;
  }
}

function openPhoto(index) {
  const image = photos[Number(index)];
  const viewer = document.getElementById("viewer");
  if (!image || !viewer) return;
  const picture = document.getElementById("viewer-img");
  picture.src = image.full || image.thumb;
  picture.alt = image.title || "線上圖片";
  const caption = [image.title, image.author, image.source, image.license].filter(Boolean).join(" · ");
  document.getElementById("viewer-caption").textContent = caption;
  const link = document.getElementById("viewer-link");
  if (image.page) {
    link.href = image.page;
    link.hidden = false;
  } else {
    link.hidden = true;
  }
  viewer.hidden = false;
}

function closePhoto() {
  const viewer = document.getElementById("viewer");
  if (!viewer) return;
  viewer.hidden = true;
  document.getElementById("viewer-img").removeAttribute("src");
}

function kicker(entry) {
  const pos = entry.kind === "de" ? entry.grammar?.pos?.[0]?.pos : entry.groups?.[0]?.pos;
  if (!pos) return "";
  return `<p class="kicker"><span>${esc(pos.zh)}</span><span class="en">${esc(pos.en)}</span></p>`;
}

function renderEntry(entry) {
  const title = displayTitle(entry);
  const pron = entry.kind === "de"
    ? `<div class="pron">${entry.syllables && entry.syllables !== entry.title ? `<span class="syll" lang="${langInfo().html}">${esc(entry.syllables)}</span>` : `<span class="pron-label">${langInfo().foreign}發音</span>`}${speakButton(entry.title, langInfo().speech, `朗讀 ${entry.title}`)}</div>`
    : `<div class="pron"><span class="syll py">${esc(entry.syllables || entry.pinyin)}</span>${speakButton(title, zhLang(), `朗讀 ${title}`)}</div>`;
  const groups = (entry.groups || []).map((group) => {
    const items = group.items.map((item, index) => (
      entry.kind === "de" ? germanSense(entry, item, index + 1) : chineseSense(item, index + 1)
    )).join("");
    return `<h3 class="pos"><span>${esc(group.pos.zh)}</span><span class="en">${esc(group.pos.en)}</span></h3>${items}`;
  }).join("");
  const more = entry.kind === "de" && entry.total > entry.shown
    ? `<p class="more">這裡列出 ${num(entry.shown)} 條常見釋義，詞庫共 ${num(entry.total)} 條。</p>`
    : "";
  return `<article class="entry">
    ${entryHead(title, kicker(entry), pron, entry.kind === "de" ? langInfo().html : "zh-Hant")}
    ${toolbar(entry)}
    ${groups ? `${sectionTitle("釋義", "Gloss")}${groups}${more}` : ""}
    ${examplesBlock(entry)}
    ${photosHtml(title)}
  </article>`;
}

function webBlocks(entry) {
  if (!entry.explanations?.length) {
    return `<p class="lede">線上沒有找到這個字的解釋。</p>`;
  }
  return entry.explanations.map((item) => {
    const meanings = (item.meanings || []).map((meaning) => `<li>${esc(meaning)}</li>`).join("");
    return `<section class="web-block">
      <h3 class="pos"><span>${esc(item.source)}</span></h3>
      ${item.title ? `<h4 class="web-title">${esc(item.title)}</h4>` : ""}
      ${item.description ? `<p class="web-desc">${esc(item.description)}</p>` : ""}
      ${meanings ? `<ol class="web-meanings">${meanings}</ol>` : ""}
      ${item.extract ? `<p class="web-extract">${esc(item.extract)}</p>` : ""}
      ${item.url ? `<p class="web-link"><a href="${esc(item.url)}" target="_blank" rel="noreferrer">查看來源</a></p>` : ""}
    </section>`;
  }).join("");
}

function renderWeb(entry) {
  const title = displayTitle(entry);
  const latin = !/[\u3400-\u9fff]/.test(title);
  const pron = `<div class="pron"><span class="pron-label">線上發音</span>${speakButton(title, latin ? langInfo().speech : zhLang(), `朗讀 ${title}`)}</div>`;
  return `<article class="entry">
    ${entryHead(title, `<p class="kicker"><span>線上釋義</span><span class="en">Web</span></p>`, pron, latin ? langInfo().html : "zh-Hant")}
    ${toolbar(entry)}
    ${sectionTitle("解釋", "Explanation")}${webBlocks(entry)}
    ${examplesBlock(entry)}
    ${photosHtml(title)}
  </article>`;
}

function renderStage() {
  if (state.entry?.kind === "web") {
    stageEl.innerHTML = renderWeb(state.entry);
    return;
  }
  if (state.entry) {
    stageEl.innerHTML = renderEntry(state.entry);
    return;
  }
  if (state.results && !(state.results.lemmas?.length || state.results.entries?.length || state.results.pinyin?.length || state.results.fulltext?.length)) {
    stageEl.innerHTML = `<div class="welcome"><p class="kicker"><span>線上釋義</span><span class="en">Web</span></p><h1 class="welcome-title">${esc(state.results.query)}</h1><p class="lede">詞庫沒有這個字，正在從線上搜尋解釋與圖片。</p></div>`;
    return;
  }
  const info = langInfo();
  const count = state.meta ? `${num(state.meta.entries)} 條中文詞目，${num(state.meta.lemmas)} 個${info.foreign}詞` : "正在讀取詞庫";
  const source = state.meta?.source ? `資料來自 ${esc(state.meta.source)}。` : "";
  stageEl.innerHTML = `<div class="welcome">
    <p class="kicker"><span>${esc(info.sub.split(" · ")[0])}</span><span class="en">中文</span></p>
    <h1 class="welcome-title">${esc(info.name)}</h1>
    <p class="lede">給桌面用的${esc(info.foreign)}、中文詞典。查一個詞，就能看到發音、詞性、釋義、拼音、例句，以及衍生和相關詞。</p>
    <p class="welcome-meta">${count}。${source}</p>
  </div>`;
}

function relatedHtml(entry) {
  if (entry.kind === "de") {
    if (!entry.related?.length) return "";
    const buttons = entry.related.map((item) => `<button type="button" data-act="open-lemma" data-q="${esc(item.lemma)}">
      <span class="related-title de" lang="${langInfo().html}">${esc(item.lemma)}</span>
      <span class="related-sub">${esc(item.pos.zh)} · ${esc(previewLine(item.preview))}</span>
    </button>`).join("");
    return `<section class="rail-block"><h2>衍生 Derivations</h2><div class="related">${buttons}</div></section>`;
  }
  if (!entry.related?.length) return "";
  const buttons = entry.related.map((item) => {
    const title = zhOf(item.traditional, item.simplified);
    return `<button type="button" data-act="open-entry" data-id="${item.id}" data-q="${esc(title)}">
      <span class="related-title zh">${esc(title)}</span>
      <span class="related-sub">${esc(item.pinyin)}${item.gloss ? ` · ${esc(item.gloss)}` : ""}</span>
    </button>`;
  }).join("");
  return `<section class="rail-block"><h2>相關詞 Related</h2><div class="related">${buttons}</div></section>`;
}

function renderRail() {
  const sheet = document.querySelector(".sheet");
  if (!state.entry) {
    railEl.innerHTML = "";
    sheet?.classList.add("is-plain");
    return;
  }
  sheet?.classList.remove("is-plain");
  const note = state.notes[bookmarkId(state.entry)] || "";
  railEl.innerHTML = `${state.entry.kind === "web" ? "" : relatedHtml(state.entry)}
    <section class="rail-block">
      <label class="note-label" for="note"><h2>筆記 Notes</h2></label>
      <textarea id="note" class="note" placeholder="寫下用法或想記住的句子">${esc(note)}</textarea>
    </section>`;
}

function toggleSave() {
  if (!state.entry) return;
  const id = bookmarkId(state.entry);
  const index = state.bookmarks.findIndex((item) => item.id === id);
  if (index >= 0) {
    state.bookmarks.splice(index, 1);
    toast("已取消收藏");
  } else {
    state.bookmarks.unshift({ id, ...snapshot(state.entry) });
    toast("已加入收藏");
  }
  state.bookmarks = state.bookmarks.slice(0, 200);
  saveJSON(storeKey("bookmarks"), state.bookmarks);
  const button = document.querySelector('[data-act="save"]');
  const on = index < 0;
  if (button) {
    button.classList.toggle("is-on", on);
    button.setAttribute("aria-pressed", on ? "true" : "false");
  }
  const label = state.bookmarks.length ? `收藏 ${state.bookmarks.length}` : "收藏";
  document.getElementById("saved-btn").textContent = label;
  const tab = document.querySelector('[data-tab="saved"]');
  if (tab) tab.textContent = label;
  if (state.tab === "saved") renderIndex();
  else updateScriptButtons();
}

function swapEntry() {
  const entry = state.entry;
  if (!entry) return;
  if (entry.kind === "de") {
    const item = entry.groups?.flatMap((group) => group.items)?.[0];
    if (!item) return toast("沒有可對調的譯文");
    const query = zhOf(item.traditional, item.simplified);
    input.value = query;
    toggleClear();
    runSearch(query, { push: true, preferId: item.entryId });
    return;
  }
  const part = entry.groups?.flatMap((group) => group.items)?.flatMap((item) => item.parts)?.find((item) => item.key);
  if (!part) return toast("沒有可對調的譯文");
  input.value = part.text;
  toggleClear();
  runSearch(part.text, { push: true });
}

function visibleHits() {
  return [...indexEl.querySelectorAll(".hit")];
}

function bind() {
  document.getElementById("brand").addEventListener("click", (event) => {
    event.preventDefault();
    input.value = "";
    toggleClear();
    showHome();
  });
  document.getElementById("search-form").addEventListener("submit", (event) => {
    event.preventDefault();
    clearTimeout(timer);
    const query = input.value.trim();
    if (!query) showHome();
    else runSearch(query, { push: true });
  });
  input.addEventListener("compositionstart", () => { composing = true; });
  input.addEventListener("compositionend", () => { composing = false; scheduleSearch(); });
  input.addEventListener("input", () => {
    toggleClear();
    if (!composing) scheduleSearch();
  });
  input.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    if (state.tab !== "search" || !state.results) return;
    const hits = visibleHits();
    if (!hits.length) return;
    event.preventDefault();
    const current = hits.findIndex((hit) => hit.classList.contains("is-current"));
    const next = event.key === "ArrowDown"
      ? Math.min(hits.length - 1, Math.max(0, current) + (current < 0 ? 0 : 1))
      : Math.max(0, current < 0 ? 0 : current - 1);
    openHit(hits[next], { push: false });
  });
  document.getElementById("clear").addEventListener("click", () => {
    input.value = "";
    toggleClear();
    input.focus();
    showHome();
  });
  document.querySelector(".langs").addEventListener("click", (event) => {
    const button = event.target.closest("[data-lang]");
    if (!button) return;
    setLang(button.dataset.lang);
  });
  document.getElementById("saved-btn").addEventListener("click", () => {
    state.tab = state.tab === "saved" ? "search" : "saved";
    renderIndex({ resetScroll: true });
  });
  document.addEventListener("click", (event) => {
    const target = event.target.closest("[data-act]");
    if (!target) return;
    const act = target.dataset.act;
    if (act === "speak") {
      event.preventDefault();
      speak(target.dataset.text, target.dataset.lang, target);
      return;
    }
    if (act === "hit") {
      openHit(target, { push: true });
      return;
    }
    if (act === "search") {
      clearTimeout(timer);
      const query = target.dataset.q || "";
      input.value = query;
      toggleClear();
      runSearch(query, { push: true, preferId: target.dataset.id ? Number(target.dataset.id) : null });
      return;
    }
    if (act === "tab") {
      state.tab = target.dataset.tab;
      renderIndex({ resetScroll: true });
      return;
    }
    if (act === "copy") {
      if (state.entry) copyText(plainText(state.entry));
      return;
    }
    if (act === "share") {
      copyText(location.href, "已複製連結");
      return;
    }
    if (act === "save") {
      toggleSave();
      return;
    }
    if (act === "swap") {
      swapEntry();
      return;
    }
    if (act === "open-lemma") {
      const query = target.dataset.q || "";
      input.value = query;
      toggleClear();
      runSearch(query, { push: true });
      return;
    }
    if (act === "open-entry") {
      const query = target.dataset.q || "";
      input.value = query;
      toggleClear();
      runSearch(query, { push: true, preferId: Number(target.dataset.id) });
      return;
    }
    if (act === "open-photo") {
      openPhoto(target.dataset.index);
      return;
    }
    if (act === "close-photo") {
      closePhoto();
    }
  });
  document.addEventListener("input", (event) => {
    if (event.target.classList?.contains("note")) captureNote();
  });
  document.addEventListener("keydown", (event) => {
    const meta = event.metaKey || event.ctrlKey;
    if (meta && event.key.toLowerCase() === "k") {
      event.preventDefault();
      input.focus();
      input.select();
      return;
    }
    if (event.key === "Escape") closePhoto();
  });
  window.addEventListener("popstate", () => {
    urlDirty = location.search.length > 0;
    const params = new URLSearchParams(location.search);
    if (params.get("id")) {
      const id = Number(params.get("id"));
      api(withLang(`/api/entry?id=${id}`)).then((entry) => {
        input.value = displayTitle(entry);
        toggleClear();
        runSearch(input.value, { preferId: id });
      }).catch(() => showHome({ fromPop: true }));
      return;
    }
    if (params.get("q")) {
      input.value = params.get("q");
      toggleClear();
      runSearch(params.get("q"));
      return;
    }
    input.value = "";
    toggleClear();
    showHome({ fromPop: true });
  });
}

async function refreshMeta() {
  try {
    state.meta = await api(withLang("/api/meta"));
  } catch {
    state.meta = null;
  }
  if (!state.entry) {
    renderStage();
    renderRail();
  }
}

async function setLang(lang) {
  if (!LANGS[lang] || lang === state.lang) return;
  captureNote();
  state.lang = lang;
  state.meta = null;
  loadStores();
  applyChrome();
  state.results = null;
  state.entry = null;
  const query = input.value.trim();
  if (query) runSearch(query, { push: true });
  else showHome();
  const saved = state.bookmarks.length;
  document.getElementById("saved-btn").textContent = saved ? `收藏 ${saved}` : "收藏";
  await refreshMeta();
}

async function init() {
  loadStores();
  applyChrome();
  updateScriptButtons();
  bind();
  if (window.speechSynthesis) window.speechSynthesis.getVoices();
  const params = new URLSearchParams(location.search);
  if (params.get("id")) {
    try {
      const entry = await api(withLang(`/api/entry?id=${params.get("id")}`));
      input.value = displayTitle(entry);
      toggleClear();
      await runSearch(input.value, { preferId: entry.id });
    } catch {
      showHome({ fromPop: true });
    }
  } else if (params.get("q")) {
    input.value = params.get("q");
    toggleClear();
    await runSearch(params.get("q"));
  } else {
    showHome({ fromPop: true });
  }
  if (!state.entry && !params.get("q") && !params.get("id")) await refreshMeta();
  else {
    try {
      state.meta = await api(withLang("/api/meta"));
    } catch {
      state.meta = null;
    }
  }
  const saved = state.bookmarks.length;
  document.getElementById("saved-btn").textContent = saved ? `收藏 ${saved}` : "收藏";
}

init();
