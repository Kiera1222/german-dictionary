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
  de: { name: "德漢字典", foreign: "德文", english: "German", code: "De", sub: "Deutsch · 中文", seal: "德", speech: "de-DE", html: "de" },
  fr: { name: "法漢字典", foreign: "法文", english: "French", code: "Fr", sub: "Français · 中文", seal: "法", speech: "fr-FR", html: "fr" },
  es: { name: "西漢字典", foreign: "西班牙文", english: "Spanish", code: "Es", sub: "Español · 中文", seal: "西", speech: "es-ES", html: "es" },
  it: { name: "意漢字典", foreign: "義大利文", english: "Italian", code: "It", sub: "Italiano · 中文", seal: "意", speech: "it-IT", html: "it" },
  pt: { name: "葡漢字典", foreign: "葡萄牙文", english: "Portuguese", code: "Pt", sub: "Português · 中文", seal: "葡", speech: "pt-PT", html: "pt" },
  ru: { name: "俄漢字典", foreign: "俄文", english: "Russian", code: "Ru", sub: "Русский · 中文", seal: "俄", speech: "ru-RU", html: "ru" },
  ar: { name: "阿漢字典", foreign: "阿拉伯文", english: "Arabic", code: "Ar", sub: "العربية · 中文", seal: "阿", speech: "ar-SA", html: "ar" },
  la: { name: "拉漢字典", foreign: "拉丁文", english: "Latin", code: "La", sub: "Latina · 中文", seal: "拉", speech: "la", html: "la" },
  ko: { name: "韓漢字典", foreign: "韓文", english: "Korean", code: "Ko", sub: "한국어 · 中文", seal: "韓", speech: "ko-KR", html: "ko" },
  ja: { name: "日漢字典", foreign: "日文", english: "Japanese", code: "Ja", sub: "日本語 · 中文", seal: "日", speech: "ja-JP", html: "ja" },
};

const SOURCE_EN = {
  "HanDeDict": "HanDeDict",
  "CFDICT": "CFDICT",
  "CC-CEDICT 西班牙文": "Spanish CC-CEDICT",
  "WikDict／維基詞典": "WikDict",
  "英文維基詞典的中阿對譯": "English Wiktionary",
  "CC-CEDICT 韓文對照": "Korean CC-CEDICT",
  "中文維基詞典": "Chinese Wiktionary",
  "英文維基詞典": "English Wiktionary",
  "中文維基百科": "Chinese Wikipedia",
  "英文維基百科": "English Wikipedia",
  "德文維基百科": "German Wikipedia",
  "德文維基詞典": "German Wiktionary",
  "法文維基百科": "French Wikipedia",
  "法文維基詞典": "French Wiktionary",
  "西班牙文維基百科": "Spanish Wikipedia",
  "西班牙文維基詞典": "Spanish Wiktionary",
  "韓文維基百科": "Korean Wikipedia",
  "韓文維基詞典": "Korean Wiktionary",
  "日文維基百科": "Japanese Wikipedia",
  "日文維基詞典": "Japanese Wiktionary",
  "義大利文維基百科": "Italian Wikipedia",
  "義大利文維基詞典": "Italian Wiktionary",
  "葡萄牙文維基百科": "Portuguese Wikipedia",
  "葡萄牙文維基詞典": "Portuguese Wiktionary",
  "俄文維基百科": "Russian Wikipedia",
  "俄文維基詞典": "Russian Wiktionary",
  "阿拉伯文維基百科": "Arabic Wikipedia",
  "阿拉伯文維基詞典": "Arabic Wiktionary",
  "拉丁文維基百科": "Latin Wikipedia",
  "拉丁文維基詞典": "Latin Wiktionary",
};

const FREE_LANGS = new Set(["de", "fr", "es", "ko", "ja"]);
const UNLOCK_PRICE = "€19.99";

function isUnlocked() {
  return Boolean(state.account?.unlocked);
}

function canUse(lang) {
  return Boolean(LANGS[lang]) && (isUnlocked() || FREE_LANGS.has(lang));
}

function initialLang() {
  const fromUrl = new URLSearchParams(location.search).get("lang");
  if (FREE_LANGS.has(fromUrl)) return fromUrl;
  const saved = localStorage.getItem("dict-lang");
  return FREE_LANGS.has(saved) ? saved : "de";
}

function initialGloss() {
  const fromUrl = new URLSearchParams(location.search).get("gloss");
  if (fromUrl === "en" || fromUrl === "zh") return fromUrl;
  return localStorage.getItem("dict-gloss") === "en" ? "en" : "zh";
}

const state = {
  lang: initialLang(),
  gloss: initialGloss(),
  tab: "search",
  results: null,
  entry: null,
  current: null,
  bookmarks: [],
  history: [],
  notes: {},
  meta: null,
  account: null,
};

function englishUI() {
  return state.gloss === "en";
}

function t(zh, en) {
  return englishUI() ? en : zh;
}

function sourceLabel(source) {
  if (!englishUI()) return source || "";
  return SOURCE_EN[source] || source || "";
}

function posText(pos) {
  if (!pos) return "";
  return englishUI() ? (pos.en || pos.zh || "") : (pos.zh || "");
}

function savedLabel() {
  const count = state.bookmarks.length;
  const name = t("收藏", "Saved");
  return count ? `${name} ${count}` : name;
}

function langInfo() {
  const info = LANGS[state.lang] || LANGS.de;
  const english = englishUI();
  const native = info.sub.split(" · ")[0];
  return {
    ...info,
    short: english ? info.code : info.seal,
    name: english ? `${info.english}–English` : `${info.seal}漢字典`,
    sub: `${native} · ${english ? "English" : "中文"}`,
    foreign: english ? info.english : info.foreign,
    glossName: english ? "English" : "中文",
  };
}

function scriptAttrs(htmlLang) {
  const dir = htmlLang === "ar" ? ' dir="rtl"' : "";
  return `lang="${htmlLang}"${dir}`;
}

function withLang(url) {
  const join = url.includes("?") ? "&" : "?";
  const gloss = state.gloss === "en" ? "&gloss=en" : "";
  return `${url}${join}lang=${encodeURIComponent(state.lang)}${gloss}`;
}

function storeKey(name) {
  const gloss = state.gloss === "en" ? "en-" : "";
  return `dict-${state.lang}-${gloss}${name}`;
}

function homePath() {
  const params = new URLSearchParams();
  if (state.lang !== "de") params.set("lang", state.lang);
  if (state.gloss === "en") params.set("gloss", "en");
  const query = params.toString();
  return query ? `/?${query}` : "/";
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
  const english = englishUI();
  document.documentElement.lang = english ? "en" : "zh-Hant";
  document.body.classList.toggle("is-en", english);
  document.querySelector(".brand-name").textContent = info.name;
  document.querySelector(".brand-sub").textContent = info.sub;
  document.querySelector(".seal").textContent = info.short;
  const hint = english ? `Search ${info.foreign} or English` : `搜尋${info.foreign}、中文或拼音`;
  input.placeholder = hint;
  const label = document.querySelector("label[for='q']");
  if (label) label.textContent = hint;
  const searchGo = document.querySelector(".search-go");
  if (searchGo) searchGo.textContent = t("查閱", "Search");
  const clear = document.getElementById("clear");
  if (clear) clear.setAttribute("aria-label", t("清除", "Clear"));
  for (const button of document.querySelectorAll(".langs [data-lang]")) {
    const lang = LANGS[button.dataset.lang];
    if (lang) button.textContent = english ? lang.code : lang.seal;
    const locked = !canUse(button.dataset.lang);
    button.classList.toggle("is-locked", locked);
    button.setAttribute("aria-pressed", button.dataset.lang === state.lang ? "true" : "false");
    if (locked) button.setAttribute("aria-label", t("永久買斷後可使用", "Included with the permanent unlock"));
    else button.removeAttribute("aria-label");
  }
  const glossNames = { zh: t("漢", "Zh"), en: t("英", "En") };
  for (const button of document.querySelectorAll(".gloss-toggle [data-gloss]")) {
    button.textContent = glossNames[button.dataset.gloss] || button.textContent;
    button.setAttribute("aria-pressed", button.dataset.gloss === state.gloss ? "true" : "false");
  }
  document.querySelector(".gloss-toggle")?.setAttribute("aria-label", t("全部字典的釋義語言", "Gloss language for every dictionary"));
  document.querySelector(".langs")?.setAttribute("aria-label", t("字典", "Dictionaries"));
  indexEl?.setAttribute("aria-label", t("詞目", "Entries"));
  railEl?.setAttribute("aria-label", t("相關詞與筆記", "Related words and notes"));
  const saved = document.getElementById("saved-btn");
  if (saved) saved.textContent = savedLabel();
  const accountBtn = document.getElementById("account-btn");
  if (accountBtn) {
    accountBtn.textContent = !state.account?.email
      ? t("登入", "Sign in")
      : state.account.unlocked ? t("已買斷", "Unlocked") : t("帳號", "Account");
  }
  for (const button of document.querySelectorAll("#viewer [data-act='close-photo']")) {
    if (button.classList.contains("viewer-backdrop")) button.setAttribute("aria-label", t("關閉", "Close"));
    else button.textContent = t("關閉", "Close");
  }
  const viewerLink = document.getElementById("viewer-link");
  if (viewerLink) viewerLink.textContent = t("開啟來源", "Open source");
  localStorage.setItem("dict-lang", state.lang);
  localStorage.setItem("dict-gloss", state.gloss);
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
  return Number(value || 0).toLocaleString(englishUI() ? "en-US" : "zh-Hant");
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
  return state.gloss === "en" ? "en-US" : "zh-TW";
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
  if (state.gloss === "en") url.searchParams.set("gloss", "en");
  else url.searchParams.delete("gloss");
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
    toast(t("這個瀏覽器沒有語音合成", "This browser cannot speak"));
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
      lines.push("", posText(group.pos));
      group.items.forEach((item, index) => {
        lines.push(`${index + 1}. ${zhOf(item.traditional, item.simplified)}  ${item.pinyin}`);
      });
    }
  } else {
    lines.push(zhOf(entry.traditional, entry.simplified), entry.pinyin);
    for (const group of entry.groups || []) {
      lines.push("", posText(group.pos));
      group.items.forEach((item, index) => {
        lines.push(`${index + 1}. ${item.parts.map((part) => part.text).join(", ")}`);
      });
    }
  }
  if (entry.examples?.length) {
    lines.push("", t("例句", "Examples"));
    for (const example of entry.examples) {
      const chinese = zhOf(example.traditional, example.simplified);
      if (chinese) lines.push(chinese);
      if (showPy(example.pinyin)) lines.push(example.pinyin);
      lines.push(example.german);
    }
  }
  return lines.join("\n").replace(/\n{3,}/g, "\n\n").trim();
}

async function copyText(text, message) {
  try {
    await navigator.clipboard.writeText(text);
    toast(message || t("已複製", "Copied"));
  } catch {
    toast(t("無法複製", "Could not copy"));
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
  stageEl.innerHTML = `<div class="welcome"><p class="kicker"><span>${t("線上釋義", "Web")}</span></p><h1 class="welcome-title">${esc(query)}</h1><p class="lede">${t("詞庫沒有這個字，正在從線上搜尋解釋與圖片。", "This word is not in the dictionary. Searching the web for a definition and images.")}</p></div>`;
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
    stageEl.innerHTML = `<div class="welcome"><p class="kicker"><span>${t("線上釋義", "Web")}</span></p><h1 class="welcome-title">${esc(query)}</h1><p class="lede">${t("線上搜尋沒有回應。請稍後再查一次。", "The web search did not respond. Try again in a moment.")}</p></div>`;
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
  } catch (error) {
    if (token !== seq) return;
    if (error.status === 402) {
      state.offer = state.lang;
      openPurchase();
      showHome();
      return;
    }
    stageEl.innerHTML = `<div class="welcome"><h1 class="welcome-title">${t("無法查閱", "Lookup failed")}</h1><p class="lede">${t("詞庫沒有回應。請確認字典已啟動。", "The dictionary did not respond. Check that it is running.")}</p></div>`;
    return;
  }
  if (token !== seq) return;
  state.results = results;
  renderIndex({ resetScroll: true });
  const exactEnglish = state.gloss === "en" ? (results.entries || []).find((item) => item.exact) : null;
  const choice = preferId
    ? { kind: "zh", id: preferId }
    : exactEnglish
      ? { kind: "zh", id: exactEnglish.id }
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
    toast(t("找不到這個詞條", "Entry not found"));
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
  const home = homePath();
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
    <span class="hit-top"><span class="hit-word" ${scriptAttrs(langInfo().html)}>${esc(item.lemma)}</span><span class="hit-pos">${esc(posText(item.pos))}</span></span>
    <span class="hit-sub">${esc(previewLine(item.preview))}</span>
  </button>`;
}

function renderEntryHit(item) {
  const title = zhOf(item.traditional, item.simplified);
  return `<button type="button" class="hit ${currentClass("zh", "", item.id)}" data-act="hit" data-kind="zh" data-id="${item.id}" data-q="${esc(title)}">
    <span class="hit-word${englishUI() ? "" : " zh"}">${esc(title)}</span>
    <span class="hit-py">${esc(item.pinyin)}</span>
    <span class="hit-sub" ${scriptAttrs(langInfo().html)}>${esc(item.gloss)}</span>
  </button>`;
}

function renderStored(item, act) {
  if (item.kind === "web") {
    return `<button type="button" class="hit" data-act="${act}" data-kind="web" data-q="${esc(item.q || "")}">
      <span class="hit-word">${esc(item.q || "")}</span>
      <span class="hit-sub">${esc(item.de || t("線上解釋", "Web definition"))}</span>
    </button>`;
  }
  const title = item.kind === "de" ? (item.de || item.q) : zhOf(item.traditional, item.simplified);
  const sub = item.kind === "de" ? (previewText(item) || item.pinyin) : (item.de || item.pinyin || "");
  const wordClass = item.kind === "de" ? "" : " zh";
  const attrs = item.kind === "zh"
    ? `data-kind="zh" data-id="${item.id}" data-q="${esc(title)}"`
    : `data-kind="de" data-q="${esc(item.q || item.de || "")}"`;
  return `<button type="button" class="hit" data-act="${act}" ${attrs}>
    <span class="hit-word${wordClass}" ${item.kind === "de" ? scriptAttrs(langInfo().html) : ""}>${esc(title)}</span>
    <span class="hit-sub">${esc(sub)}</span>
  </button>`;
}

function previewText(item) {
  return zhOf(item.traditional, item.simplified);
}

function renderIndex({ resetScroll = false } = {}) {
  const previous = indexEl.scrollTop;
  const tabs = `<div class="index-tabs">
    <button type="button" data-act="tab" data-tab="search" aria-pressed="${state.tab === "search" ? "true" : "false"}">${t("查閱", "Search")}</button>
    <button type="button" data-act="tab" data-tab="saved" aria-pressed="${state.tab === "saved" ? "true" : "false"}">${savedLabel()}</button>
  </div>`;
  let body = "";
  if (state.tab === "saved") {
    body = state.bookmarks.length
      ? state.bookmarks.map((item) => renderStored(item, "search")).join("")
      : `<div class="saved-empty">${t("還沒有收藏。打開詞條後，可以按「收藏」留在這台瀏覽器。", "Nothing saved yet. Open an entry and choose Saved to keep it in this browser.")}</div>`;
  } else if (state.results) {
    const sections = [
      [langInfo().foreign, (state.results.lemmas || []).map(renderLemmaHit).join("")],
      [langInfo().glossName, (state.results.entries || []).map(renderEntryHit).join("")],
      [t("拼音", "Pinyin"), (state.results.pinyin || []).map(renderEntryHit).join("")],
      [t("詞條內文", "In entries"), (state.results.fulltext || []).map(renderEntryHit).join("")],
    ].filter(([, html]) => html);
    if (sections.length) {
      body = sections.map(([label, html]) => `<p class="index-label">${label}</p>${html}`).join("");
    } else if (state.current?.kind === "web") {
      body = `<p class="index-label">${t("線上", "Web")}</p><button type="button" class="hit is-current" data-act="hit" data-kind="web" data-q="${esc(state.results.query)}"><span class="hit-word">${esc(state.results.query)}</span><span class="hit-sub">${t("線上解釋與圖片", "Web definition and images")}</span></button>`;
    } else {
      body = `<div class="index-empty"><p>${englishUI() ? `No match for <strong>${esc(state.results.query)}</strong>` : `找不到「<strong>${esc(state.results.query)}</strong>」`}</p><p>${t("正在改從線上搜尋。", "Searching the web.")}</p></div>`;
    }
  } else if (state.history.length) {
    body = `<p class="index-label">${t("最近查閱", "Recent")}</p>${state.history.map((item) => renderStored(item, "search")).join("")}`;
  } else {
    const info = langInfo();
    body = `<div class="saved-empty">${englishUI() ? `Type a ${esc(info.foreign)} or English word.` : `輸入${esc(info.foreign)}、中文或拼音開始查閱。`}</div>`;
  }
  indexEl.innerHTML = tabs + body;
  indexEl.scrollTop = resetScroll ? 0 : previous;
  updateScriptButtons();
}

function sectionTitle(zh, en) {
  if (englishUI()) return `<h2 class="section-title"><span>${en}</span></h2>`;
  return `<h2 class="section-title"><span>${zh}</span><span class="en">${en}</span></h2>`;
}

function posHeading(pos) {
  if (englishUI()) return `<h3 class="pos"><span>${esc(pos.en || pos.zh)}</span></h3>`;
  return `<h3 class="pos"><span>${esc(pos.zh)}</span><span class="en">${esc(pos.en)}</span></h3>`;
}

function speakButton(text, lang, label) {
  return `<button type="button" class="speak" data-act="speak" data-lang="${esc(lang)}" data-text="${esc(text)}" aria-label="${esc(label)}">${ICON.volume}</button>`;
}

function tagsHtml(item) {
  const tags = [];
  if (item.unverified) tags.push(`<span class="tag warn">${t("未審訂", "Unchecked")}</span>`);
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
      ${line.length ? `<p class="sense-extra"><span>${t("其他說法", "Also")}</span>${glossHtml(line)}</p>` : ""}
      ${blocks.map((text) => `<p class="explain">${esc(text)}</p>`).join("")}
      ${tagsHtml(item)}
    </div>
    ${speakButton(word, zhLang(), `${t("朗讀", "Speak")} ${word}`)}
  </div>`;
}

function chineseSense(item, number) {
  const speech = item.parts.map((part) => part.text).join(". ");
  return `<div class="sense">
    <span class="sense-no">${number}</span>
    <div>
      <p class="gloss-line" ${scriptAttrs(langInfo().html)}>${glossHtml(item.parts)}</p>
      ${tagsHtml(item)}
    </div>
    ${speech ? speakButton(speech, langInfo().speech, `${t("朗讀", "Speak")} ${speech}`) : "<span></span>"}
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
        <p class="example-de" ${scriptAttrs(langInfo().html)}>${german}</p>
      </blockquote>
      <div class="example-audio">
        ${chinese ? speakButton(chinese, zhLang(), `${t("朗讀例句", "Speak the example in")} ${langInfo().glossName}`) : ""}
        ${speakButton(example.german, langInfo().speech, `${t("朗讀例句", "Speak the example in")} ${langInfo().foreign}`)}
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
  return `<div id="example-slot" data-q="${esc(query)}" data-side="${exampleSide(entry)}">${sectionTitle("例句", "Examples")}<p class="more">${t("正在搜尋例句…", "Looking up examples…")}</p></div>`;
}

function toolbar(entry) {
  const on = isSaved(entry);
  const swap = entry.kind === "web" ? "" : `<button type="button" class="tool" data-act="swap">${ICON.swap}<span>${t("對調", "Swap")}</span></button>`;
  return `<div class="toolbar" role="toolbar" aria-label="${t("詞條動作", "Entry actions")}">
    <button type="button" class="tool" data-act="copy">${ICON.copy}<span>${t("複製", "Copy")}</span></button>
    ${swap}
    <button type="button" class="tool tool-save${on ? " is-on" : ""}" data-act="save" aria-pressed="${on ? "true" : "false"}">${ICON.bookmark}<span>${t("收藏", "Save")}</span></button>
    <button type="button" class="tool" data-act="share">${ICON.share}<span>${t("分享", "Share")}</span></button>
  </div>`;
}

function entryHead(title, kickerHtml, pronHtml, htmlLang) {
  const wordClass = htmlLang === "zh-Hant" ? "zh" : "lex";
  return `<header class="entry-head">
    <div>
      ${kickerHtml || ""}
      <h1 class="hw ${wordClass}" ${scriptAttrs(htmlLang || "zh-Hant")}>${esc(title)}</h1>
      ${pronHtml || ""}
    </div>
    <button type="button" class="lead-photo" id="lead-photo" hidden data-act="open-photo" data-index="0" aria-label="${t("查看圖片", "View image")}"><img alt="" referrerpolicy="no-referrer"></button>
  </header>`;
}

function photosHtml(query) {
  return `${sectionTitle("圖片", "Images")}
    <p class="photo-note">${t("從線上搜尋，圖片不存入字典。", "Searched online. Images are not stored in the dictionary.")}</p>
    <div class="photo-grid" id="image-grid" data-q="${esc(query)}"><p class="more">${t("正在從線上搜尋圖片…", "Looking up images…")}</p></div>`;
}

function paintImages(images) {
  const grid = document.getElementById("image-grid");
  const lead = document.getElementById("lead-photo");
  photos = images || [];
  if (!grid) return;
  if (!photos.length) {
    grid.innerHTML = `<p class="more">${t("線上沒有找到圖片。", "No images found.")}</p>`;
    if (lead) lead.hidden = true;
    return;
  }
  grid.innerHTML = photos.map((image, index) => {
    const credit = [image.source, image.license].filter(Boolean).join(" · ");
    return `<button type="button" class="photo-card" data-act="open-photo" data-index="${index}">
      <img src="${esc(image.thumb)}" alt="${esc(image.title || t("線上圖片", "Image"))}" loading="lazy" referrerpolicy="no-referrer">
      <span>${esc(credit || image.title || "")}</span>
    </button>`;
  }).join("");
  if (lead) {
    lead.hidden = false;
    const image = lead.querySelector("img");
    image.src = photos[0].thumb;
    image.alt = photos[0].title || t("線上圖片", "Image");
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
      current.innerHTML = `${sectionTitle("例句", "Examples")}<p class="more">${t("線上沒有找到這個字的例句。", "No examples found.")}</p>`;
      return;
    }
    const note = `<p class="photo-note">${englishUI() ? `Examples from <a href="https://tatoeba.org" target="_blank" rel="noreferrer">Tatoeba</a>, licensed CC BY 2.0 FR. They are not stored in the dictionary.` : `例句來自 <a href="https://tatoeba.org" target="_blank" rel="noreferrer">Tatoeba</a>，授權 CC BY 2.0 FR，不存入字典。`}</p>`;
    current.innerHTML = examplesHtml({ examples }, note);
  } catch {
    if (token !== seq) return;
    const current = document.getElementById("example-slot");
    if (current && current.dataset.q === query) {
      current.innerHTML = `${sectionTitle("例句", "Examples")}<p class="more">${t("例句暫時搜尋不到。", "Examples are unavailable right now.")}</p>`;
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
    if (current && current.dataset.q === query) current.innerHTML = `<p class="more">${t("線上圖片暫時搜尋不到。", "Images are unavailable right now.")}</p>`;
  }
}

function openPhoto(index) {
  const image = photos[Number(index)];
  const viewer = document.getElementById("viewer");
  if (!image || !viewer) return;
  const picture = document.getElementById("viewer-img");
  picture.src = image.full || image.thumb;
  picture.alt = image.title || t("線上圖片", "Image");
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
  if (englishUI()) return `<p class="kicker"><span>${esc(pos.en || pos.zh)}</span></p>`;
  return `<p class="kicker"><span>${esc(pos.zh)}</span><span class="en">${esc(pos.en)}</span></p>`;
}

function renderEntry(entry) {
  const title = displayTitle(entry);
  const pron = entry.kind === "de"
    ? `<div class="pron">${entry.syllables && entry.syllables !== entry.title ? `<span class="syll" lang="${langInfo().html}">${esc(entry.syllables)}</span>` : `<span class="pron-label">${englishUI() ? `${langInfo().foreign} pronunciation` : `${langInfo().foreign}發音`}</span>`}${speakButton(entry.title, langInfo().speech, `${t("朗讀", "Speak")} ${entry.title}`)}</div>`
    : `<div class="pron">${entry.syllables || entry.pinyin ? `<span class="syll py">${esc(entry.syllables || entry.pinyin)}</span>` : `<span class="pron-label">${englishUI() ? `${langInfo().glossName} pronunciation` : `${langInfo().glossName}發音`}</span>`}${speakButton(title, zhLang(), `${t("朗讀", "Speak")} ${title}`)}</div>`;
  const groups = (entry.groups || []).map((group) => {
    const items = group.items.map((item, index) => (
      entry.kind === "de" ? germanSense(entry, item, index + 1) : chineseSense(item, index + 1)
    )).join("");
    return `${posHeading(group.pos)}${items}`;
  }).join("");
  const more = entry.kind === "de" && entry.total > entry.shown
    ? `<p class="more">${englishUI() ? `Showing ${num(entry.shown)} common glosses of ${num(entry.total)}.` : `這裡列出 ${num(entry.shown)} 條常見釋義，詞庫共 ${num(entry.total)} 條。`}</p>`
    : "";
  return `<article class="entry">
    ${entryHead(title, kicker(entry), pron, entry.kind === "de" ? langInfo().html : (state.gloss === "en" ? "en" : "zh-Hant"))}
    ${toolbar(entry)}
    ${groups ? `${sectionTitle("釋義", "Gloss")}${groups}${more}` : ""}
    ${examplesBlock(entry)}
    ${photosHtml(title)}
  </article>`;
}

function webBlocks(entry) {
  if (!entry.explanations?.length) {
    return `<p class="lede">${t("線上沒有找到這個字的解釋。", "No web definition found.")}</p>`;
  }
  return entry.explanations.map((item) => {
    const meanings = (item.meanings || []).map((meaning) => `<li>${esc(meaning)}</li>`).join("");
    return `<section class="web-block">
      <h3 class="pos"><span>${esc(sourceLabel(item.source))}</span></h3>
      ${item.title ? `<h4 class="web-title">${esc(item.title)}</h4>` : ""}
      ${item.description ? `<p class="web-desc">${esc(item.description)}</p>` : ""}
      ${meanings ? `<ol class="web-meanings">${meanings}</ol>` : ""}
      ${item.extract ? `<p class="web-extract">${esc(item.extract)}</p>` : ""}
      ${item.url ? `<p class="web-link"><a href="${esc(item.url)}" target="_blank" rel="noreferrer">${t("查看來源", "Source")}</a></p>` : ""}
    </section>`;
  }).join("");
}

function renderWeb(entry) {
  const title = displayTitle(entry);
  const latin = !/[\u3400-\u9fff]/.test(title);
  const pron = `<div class="pron"><span class="pron-label">${t("線上發音", "Pronunciation")}</span>${speakButton(title, latin ? langInfo().speech : zhLang(), `${t("朗讀", "Speak")} ${title}`)}</div>`;
  return `<article class="entry">
    ${entryHead(title, `<p class="kicker"><span>${t("線上釋義", "Web")}</span></p>`, pron, latin ? langInfo().html : (englishUI() ? "en" : "zh-Hant"))}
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
    stageEl.innerHTML = `<div class="welcome"><p class="kicker"><span>${t("線上釋義", "Web")}</span></p><h1 class="welcome-title">${esc(state.results.query)}</h1><p class="lede">${t("詞庫沒有這個字，正在從線上搜尋解釋與圖片。", "This word is not in the dictionary. Searching the web for a definition and images.")}</p></div>`;
    return;
  }
  const info = langInfo();
  const count = state.meta
    ? (englishUI()
      ? `${num(state.meta.entries)} English entries, ${num(state.meta.lemmas)} ${esc(info.foreign)} words`
      : `${num(state.meta.entries)} 條${info.glossName}詞目，${num(state.meta.lemmas)} 個${info.foreign}詞`)
    : t("正在讀取詞庫", "Loading the dictionary");
  const source = state.meta?.source
    ? (englishUI() ? `Source: ${esc(sourceLabel(state.meta.source))}.` : `資料來自 ${esc(state.meta.source)}。`)
    : "";
  const lede = englishUI()
    ? `A desktop ${esc(info.foreign)}–English dictionary. Look up a word to see pronunciation, part of speech, glosses, examples, and related words.`
    : `給桌面用的${esc(info.foreign)}、中文詞典。查一個詞，就能看到發音、詞性、釋義、拼音、例句，以及衍生和相關詞。`;
  stageEl.innerHTML = `<div class="welcome">
    <p class="kicker"><span>${esc(info.sub.split(" · ")[0])}</span><span class="en">${esc(info.glossName)}</span></p>
    <h1 class="welcome-title">${esc(info.name)}</h1>
    <p class="lede">${lede}</p>
    <p class="welcome-meta">${count}。${source}</p>
  </div>`;
}

function relatedHtml(entry) {
  if (entry.kind === "de") {
    if (!entry.related?.length) return "";
    const buttons = entry.related.map((item) => `<button type="button" data-act="open-lemma" data-q="${esc(item.lemma)}">
      <span class="related-title de" ${scriptAttrs(langInfo().html)}>${esc(item.lemma)}</span>
      <span class="related-sub">${esc(posText(item.pos))} · ${esc(previewLine(item.preview))}</span>
    </button>`).join("");
    return `<section class="rail-block">${sectionTitle("衍生", "Related")}<div class="related">${buttons}</div></section>`;
  }
  if (!entry.related?.length) return "";
  const buttons = entry.related.map((item) => {
    const title = zhOf(item.traditional, item.simplified);
    return `<button type="button" data-act="open-entry" data-id="${item.id}" data-q="${esc(title)}">
      <span class="related-title${englishUI() ? "" : " zh"}">${esc(title)}</span>
      <span class="related-sub">${esc(item.pinyin)}${item.gloss ? ` · ${esc(item.gloss)}` : ""}</span>
    </button>`;
  }).join("");
  return `<section class="rail-block">${sectionTitle("相關詞", "Related")}<div class="related">${buttons}</div></section>`;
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
      <label class="note-label" for="note">${sectionTitle("筆記", "Notes")}</label>
      <textarea id="note" class="note" placeholder="${t("寫下用法或想記住的句子", "Write a usage note or a sentence to remember")}">${esc(note)}</textarea>
    </section>`;
}

function toggleSave() {
  if (!state.entry) return;
  const id = bookmarkId(state.entry);
  const index = state.bookmarks.findIndex((item) => item.id === id);
  if (index >= 0) {
    state.bookmarks.splice(index, 1);
    toast(t("已取消收藏", "Removed"));
  } else {
    state.bookmarks.unshift({ id, ...snapshot(state.entry) });
    toast(t("已加入收藏", "Saved"));
  }
  state.bookmarks = state.bookmarks.slice(0, 200);
  saveJSON(storeKey("bookmarks"), state.bookmarks);
  const button = document.querySelector('[data-act="save"]');
  const on = index < 0;
  if (button) {
    button.classList.toggle("is-on", on);
    button.setAttribute("aria-pressed", on ? "true" : "false");
  }
  const label = savedLabel();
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
    if (!item) return toast(t("沒有可對調的譯文", "Nothing to swap"));
    const query = zhOf(item.traditional, item.simplified);
    input.value = query;
    toggleClear();
    runSearch(query, { push: true, preferId: item.entryId });
    return;
  }
  const part = entry.groups?.flatMap((group) => group.items)?.flatMap((item) => item.parts)?.find((item) => item.key);
  if (!part) return toast(t("沒有可對調的譯文", "Nothing to swap"));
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
    if (!canUse(button.dataset.lang)) {
      state.offer = button.dataset.lang;
      openPurchase();
      return;
    }
    setLang(button.dataset.lang);
  });
  document.querySelector(".gloss-toggle").addEventListener("click", (event) => {
    const button = event.target.closest("[data-gloss]");
    if (!button) return;
    setGloss(button.dataset.gloss);
  });
  document.getElementById("account-btn").addEventListener("click", () => openPurchase());
  document.getElementById("purchase-form").addEventListener("submit", (event) => event.preventDefault());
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
      copyText(location.href, t("已複製連結", "Link copied"));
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
      return;
    }
    if (act === "close-purchase") {
      closePurchase();
      return;
    }
    if (act === "register") {
      accountAction("/api/register");
      return;
    }
    if (act === "login") {
      accountAction("/api/login");
      return;
    }
    if (act === "logout") {
      logoutAccount();
      return;
    }
    if (act === "buy") {
      buyUnlock();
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
    if (event.key === "Escape") {
      closePurchase();
      closePhoto();
    }
  });
  window.addEventListener("popstate", () => {
    urlDirty = location.search.length > 0;
    const params = new URLSearchParams(location.search);
    const requested = LANGS[params.get("lang")] ? params.get("lang") : "de";
    if (!canUse(requested)) {
      state.offer = requested;
      openPurchase();
    }
    const lang = canUse(requested) ? requested : state.lang;
    const gloss = params.get("gloss") === "en" ? "en" : "zh";
    if (lang !== state.lang || gloss !== state.gloss) {
      captureNote();
      state.lang = lang;
      state.gloss = gloss;
      loadStores();
      applyChrome();
    }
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

function accountError(code) {
  const messages = {
    "bad-login": ["email 或密碼不正確。", "The email or password is incorrect."],
    "email-taken": ["這個 email 已經註冊。", "This email is already registered."],
    "weak-password": ["密碼至少 8 個字。", "Use at least 8 characters."],
    "bad-email": ["請輸入有效的 email。", "Enter a valid email."],
    "unauthorized": ["請先登入。", "Sign in first."],
  };
  const pair = messages[code] || ["帳號沒有回應。", "The account service did not respond."];
  return t(pair[0], pair[1]);
}

function openPurchase() {
  const panel = document.getElementById("purchase");
  if (!panel) return;
  const signedIn = Boolean(state.account?.email);
  document.getElementById("purchase-kicker").textContent = t("一次買斷", "One-time purchase");
  document.getElementById("purchase-title").textContent = state.account?.unlocked
    ? t("已買斷", "Unlocked")
    : t("永久買斷", "Unlock permanently");
  const price = document.getElementById("purchase-price");
  price.hidden = Boolean(state.account?.unlocked);
  price.textContent = UNLOCK_PRICE;
  document.getElementById("purchase-body").textContent = englishUI()
    ? `German, French, Spanish, Korean, and Japanese stay free. One purchase of ${UNLOCK_PRICE} permanently unlocks Italian, Portuguese, Russian, Arabic, and Latin. Sign in on another computer or browser to use the unlock again.`
    : `德文、法文、西班牙文、韓文、日文可以免費使用。一次買斷 ${UNLOCK_PRICE} 後，義大利文、葡萄牙文、俄文、阿拉伯文、拉丁文會永久開放。登入這個帳號後，換電腦、換瀏覽器或清掉資料也能繼續使用。`;
  document.getElementById("purchase-form").hidden = signedIn;
  document.getElementById("account-password").placeholder = t("密碼", "Password");
  const signed = document.getElementById("purchase-signed");
  signed.hidden = !signedIn;
  signed.textContent = signedIn ? state.account.email : "";
  document.querySelector("[data-act='register']").hidden = signedIn;
  document.querySelector("[data-act='login']").hidden = signedIn;
  document.querySelector("[data-act='buy']").hidden = !signedIn || state.account.unlocked;
  document.querySelector("[data-act='logout']").hidden = !signedIn;
  document.querySelector("[data-act='register']").textContent = t("註冊", "Register");
  document.querySelector("[data-act='login']").textContent = t("登入", "Sign in");
  document.querySelector("[data-act='buy']").textContent = t(`永久買斷 ${UNLOCK_PRICE}`, `Buy permanently ${UNLOCK_PRICE}`);
  document.querySelector("[data-act='logout']").textContent = t("登出", "Sign out");
  document.querySelector(".purchase-close").textContent = t("關閉", "Close");
  panel.hidden = false;
}

function closePurchase() {
  const panel = document.getElementById("purchase");
  if (panel) panel.hidden = true;
}

async function postAccount(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(payload.error || "bad-json");
    error.status = response.status;
    throw error;
  }
  return payload;
}

async function refreshAccount() {
  try {
    const account = await api("/api/account");
    state.account = account.email ? account : null;
  } catch {
    state.account = null;
  }
  applyChrome();
}

function accountFields() {
  return {
    email: document.getElementById("account-email").value,
    password: document.getElementById("account-password").value,
  };
}

async function finishAccount(account, message) {
  state.account = account.email ? account : null;
  const offer = state.offer;
  document.getElementById("account-password").value = "";
  applyChrome();
  if (message) toast(message);
  if (state.account?.unlocked && canUse(offer)) {
    closePurchase();
    await setLang(offer);
    return;
  }
  openPurchase();
}

async function accountAction(url) {
  try {
    const account = await postAccount(url, accountFields());
    const message = account.unlocked
      ? t("已登入，買斷狀態已找回。", "Signed in. The unlock is available.")
      : t("已登入。", "Signed in.");
    await finishAccount(account, message);
  } catch (error) {
    toast(accountError(error.message));
  }
}

async function logoutAccount() {
  try {
    await postAccount("/api/logout");
  } catch {
    /* the local session is cleared below */
  }
  state.account = null;
  document.getElementById("account-password").value = "";
  applyChrome();
  if (!canUse(state.lang)) {
    state.offer = state.lang;
    await setLang("de");
  }
  openPurchase();
  toast(t("已登出。", "Signed out."));
}

async function buyUnlock() {
  try {
    const account = await postAccount("/api/purchase");
    await finishAccount(account, t("已永久買斷，全部語言都可以使用。", "Unlocked permanently. Every language is available."));
  } catch (error) {
    toast(accountError(error.message));
  }
}

async function setLang(lang) {
  if (!canUse(lang) || lang === state.lang) return;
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
  document.getElementById("saved-btn").textContent = savedLabel();
  await refreshMeta();
}

async function setGloss(gloss) {
  if (gloss !== "zh" && gloss !== "en") return;
  if (gloss === state.gloss) return;
  captureNote();
  state.gloss = gloss;
  state.meta = null;
  loadStores();
  applyChrome();
  state.results = null;
  state.entry = null;
  const query = input.value.trim();
  if (query) runSearch(query, { push: true });
  else showHome();
  const saved = state.bookmarks.length;
  document.getElementById("saved-btn").textContent = savedLabel();
  await refreshMeta();
}

async function init() {
  loadStores();
  applyChrome();
  updateScriptButtons();
  bind();
  if (window.speechSynthesis) window.speechSynthesis.getVoices();
  await refreshAccount();
  const params = new URLSearchParams(location.search);
  const requested = params.get("lang") || localStorage.getItem("dict-lang");
  if (canUse(requested) && requested !== state.lang) state.lang = requested;
  applyChrome();
  if (LANGS[requested] && !canUse(requested)) {
    state.offer = requested;
    openPurchase();
  }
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
  document.getElementById("saved-btn").textContent = savedLabel();
}

init();
