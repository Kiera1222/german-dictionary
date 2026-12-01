"""Live web lookup for images and definitions. Nothing is written to the dictionary database."""

from __future__ import annotations

import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = "DeZhDictionary/1.0 (local desktop German-Chinese dictionary)"
TTL = 600
_cache: dict[str, tuple[float, object]] = {}
TAG = re.compile(r"<[^>]+>")
SPACE = re.compile(r"\s+")
MEANING = re.compile(r"^\[(\d+)\]\s*(.+)$")
NUMBERED = re.compile(r"^\d+\.\s+(.+)$")


def clean_query(value: str) -> str:
    text = "".join(char for char in (value or "") if char >= " " and char != "\x7f")
    return SPACE.sub(" ", text).strip()[:80]


def cached(key: str, build):
    now = time.time()
    hit = _cache.get(key)
    if hit and now - hit[0] < TTL:
        return hit[1]
    value = build()
    _cache[key] = (now, value)
    if len(_cache) > 240:
        oldest = sorted(_cache, key=lambda item: _cache[item][0])[:80]
        for item in oldest:
            _cache.pop(item, None)
    return value


def get_json(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError):
        return None


def plain(value: str) -> str:
    return SPACE.sub(" ", TAG.sub("", value or "")).strip()


def trim(text: str, limit: int = 460) -> str:
    text = plain(text)
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for sep in ("。", "！", "？", ". "):
        pos = cut.rfind(sep)
        if pos > 160:
            end = pos + (1 if sep != ". " else 1)
            return cut[: end if sep != ". " else pos + 1].strip()
    return cut.rstrip() + "…"


def mentioned(query: str, *parts: str) -> bool:
    needle = query.casefold()
    haystack = " ".join(plain(part) for part in parts).casefold()
    return bool(needle) and needle in haystack


def wiki_search(host: str, query: str) -> dict | None:
    url = (
        f"https://{host}/w/api.php?action=query&list=search&srlimit=4&format=json&utf8=1&srsearch="
        + urllib.parse.quote(query)
    )
    data = get_json(url)
    hits = ((data or {}).get("query") or {}).get("search") or []
    for hit in hits:
        if mentioned(query, hit.get("title") or "", hit.get("snippet") or ""):
            return hit
    return None


def wiki_page(host: str, title: str, source: str, lang: str) -> dict | None:
    if lang == "zh":
        url = (
            "https://zh.wikipedia.org/w/api.php?action=query&format=json&utf8=1&redirects=1"
            "&variant=zh-hant&prop=extracts|info&inprop=url&exintro=1&explaintext=1&exchars=520&titles="
            + urllib.parse.quote(title)
        )
        data = get_json(url)
        pages = ((data or {}).get("query") or {}).get("pages") or {}
        if not pages:
            return None
        page = next(iter(pages.values()))
        if page.get("missing") is not None or int(page.get("pageid") or 0) < 0:
            return None
        extract = trim(page.get("extract") or "")
        if len(extract) < 20:
            return None
        return {
            "source": source,
            "lang": lang,
            "title": page.get("title") or title,
            "url": page.get("fullurl") or "",
            "description": "",
            "extract": extract,
            "meanings": [],
        }
    url = f"https://{host}/api/rest_v1/page/summary/" + urllib.parse.quote(title, safe="")
    data = get_json(url)
    if not data or data.get("type") == "https://mediawiki.org/wiki/HyperSwitch/errors/not_found":
        return None
    extract = trim(data.get("extract") or "")
    if len(extract) < 20:
        return None
    page = ((data.get("content_urls") or {}).get("desktop") or {}).get("page") or ""
    return {
        "source": source,
        "lang": lang,
        "title": data.get("title") or title,
        "url": page,
        "description": plain(data.get("description") or ""),
        "extract": extract,
        "meanings": [],
    }


def wikipedia(host: str, query: str, source: str, lang: str) -> dict | None:
    hit = wiki_search(host, query)
    if not hit:
        return None
    return wiki_page(host, hit.get("title") or query, source, lang)


def wiktionary(host: str, query: str, source: str, lang: str) -> dict | None:
    url = (
        f"https://{host}/w/api.php?action=query&format=json&utf8=1&redirects=1"
        "&prop=extracts|info&inprop=url&explaintext=1&exchars=1800&titles="
        + urllib.parse.quote(query)
    )
    if lang == "zh":
        url += "&variant=zh-hant"
    data = get_json(url)
    pages = ((data or {}).get("query") or {}).get("pages") or {}
    if not pages:
        return None
    page = next(iter(pages.values()))
    if page.get("missing") is not None or int(page.get("pageid") or 0) < 0:
        return None
    title = page.get("title") or ""
    if not mentioned(query, title):
        return None
    extract = page.get("extract") or ""
    chunk = extract
    if "Bedeutungen:" in extract:
        chunk = extract.split("Bedeutungen:", 1)[1]
        chunk = re.split(r"\n(?:Herkunft|Synonyme|Beispiele|Charakteristische|Wortbildungen):", chunk)[0]
    meanings = []
    for line in chunk.splitlines():
        line = line.strip()
        match = MEANING.match(line) or NUMBERED.match(line)
        if match:
            meanings.append(match.group(2) if match.re is MEANING else match.group(1))
        if len(meanings) >= 6:
            break
    meanings = [plain(item) for item in meanings if plain(item)]
    if not meanings:
        return None
    return {
        "source": source,
        "lang": lang,
        "title": title,
        "url": page.get("fullurl") or "",
        "description": "",
        "extract": "",
        "meanings": meanings,
    }


def explanations_for(query: str, dict_lang: str = "de") -> list[dict]:
    foreign = {
        "de": [
            ("de.wikipedia.org", "德文維基百科", "de", wikipedia),
            ("de.wiktionary.org", "德文維基詞典", "de", wiktionary),
        ],
        "fr": [
            ("fr.wikipedia.org", "法文維基百科", "fr", wikipedia),
            ("fr.wiktionary.org", "法文維基詞典", "fr", wiktionary),
        ],
        "es": [
            ("es.wikipedia.org", "西班牙文維基百科", "es", wikipedia),
            ("es.wiktionary.org", "西班牙文維基詞典", "es", wiktionary),
        ],
        "ko": [
            ("ko.wikipedia.org", "韓文維基百科", "ko", wikipedia),
            ("ko.wiktionary.org", "韓文維基詞典", "ko", wiktionary),
        ],
        "ja": [
            ("ja.wikipedia.org", "日文維基百科", "ja", wikipedia),
            ("ja.wiktionary.org", "日文維基詞典", "ja", wiktionary),
        ],
        "it": [
            ("it.wikipedia.org", "義大利文維基百科", "it", wikipedia),
            ("it.wiktionary.org", "義大利文維基詞典", "it", wiktionary),
        ],
        "pt": [
            ("pt.wikipedia.org", "葡萄牙文維基百科", "pt", wikipedia),
            ("pt.wiktionary.org", "葡萄牙文維基詞典", "pt", wiktionary),
        ],
        "ru": [
            ("ru.wikipedia.org", "俄文維基百科", "ru", wikipedia),
            ("ru.wiktionary.org", "俄文維基詞典", "ru", wiktionary),
        ],
        "ar": [
            ("ar.wikipedia.org", "阿拉伯文維基百科", "ar", wikipedia),
            ("ar.wiktionary.org", "阿拉伯文維基詞典", "ar", wiktionary),
        ],
        "la": [
            ("la.wikipedia.org", "拉丁文維基百科", "la", wikipedia),
            ("la.wiktionary.org", "拉丁文維基詞典", "la", wiktionary),
        ],
    }.get(dict_lang, [])
    jobs = [("zh.wikipedia.org", query, "中文維基百科", "zh", wikipedia)]
    jobs.extend((host, query, source, code, fn) for host, source, code, fn in foreign)
    jobs.append(("en.wikipedia.org", query, "英文維基百科", "en", wikipedia))
    found: list[dict] = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = [pool.submit(fn, host, text, source, lang) for host, text, source, lang, fn in jobs]
        for future in futures:
            try:
                item = future.result()
            except Exception:
                item = None
            if item:
                found.append(item)
    return found[:4]


def license_label(code: str, version: str) -> str:
    names = {
        "by": "CC BY",
        "by-sa": "CC BY-SA",
        "by-nc": "CC BY-NC",
        "by-nc-sa": "CC BY-NC-SA",
        "by-nd": "CC BY-ND",
        "by-nc-nd": "CC BY-NC-ND",
        "cc0": "CC0",
        "pdm": "Public domain",
    }
    label = names.get((code or "").lower(), "")
    if label and version and code not in {"cc0", "pdm"}:
        label = f"{label} {version}"
    return label


def image_row(thumb: str, full: str, page: str, title: str, author: str, license_text: str, source: str) -> dict | None:
    if not thumb.startswith("https://") or not full.startswith("https://"):
        return None
    return {
        "thumb": thumb,
        "full": full,
        "page": page if page.startswith("https://") else "",
        "title": plain(title)[:120],
        "author": plain(author)[:80],
        "license": license_text,
        "source": source,
    }


def commons_images(query: str) -> list[dict]:
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": query,
            "gsrnamespace": "6",
            "gsrlimit": "16",
            "prop": "imageinfo",
            "iiprop": "url|mime",
            "iiurlwidth": "640",
        }
    )
    data = get_json(url)
    pages = list((((data or {}).get("query") or {}).get("pages") or {}).values())
    pages.sort(key=lambda page: page.get("index") or 0)
    rows = []
    allowed = {"image/jpeg", "image/png", "image/webp", "image/gif"}
    for page in pages:
        info = (page.get("imageinfo") or [{}])[0]
        if info.get("mime") not in allowed:
            continue
        title = (page.get("title") or "").removeprefix("File:").replace("_", " ")
        thumb = info.get("thumburl") or ""
        full = info.get("url") or thumb
        file_title = page.get("title") or ""
        page_url = "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(file_title.replace(" ", "_"), safe=":/()%")
        row = image_row(thumb, full, page_url, title, "", "", "Wikimedia Commons")
        if row:
            rows.append(row)
    return rows


def openverse_images(query: str) -> list[dict]:
    url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(
        {"q": query, "page_size": "16", "mature": "false"}
    )
    data = get_json(url)
    rows = []
    for item in (data or {}).get("results") or []:
        full = item.get("url") or ""
        thumb = item.get("thumbnail") or full
        if thumb.endswith(".svg") or full.endswith(".svg"):
            continue
        provider = (item.get("provider") or item.get("source") or "Openverse").replace("_", " ")
        row = image_row(
            thumb,
            full,
            item.get("foreign_landing_url") or "",
            item.get("title") or query,
            item.get("creator") or "",
            license_label(item.get("license") or "", item.get("license_version") or ""),
            provider,
        )
        if row:
            rows.append(row)
    return rows


def gather_images(query: str) -> list[dict]:
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(commons_images, query), pool.submit(openverse_images, query)]
        groups = []
        for job in jobs:
            try:
                groups.append(job.result())
            except Exception:
                groups.append([])
    ranked = []
    for group in groups:
        matched = [row for row in group if mentioned(query, row["title"])]
        rest = [row for row in group if row not in matched]
        ranked.extend(matched)
        ranked.extend(rest)
    seen: set[str] = set()
    images = []
    for row in ranked:
        if row["thumb"] in seen:
            continue
        seen.add(row["thumb"])
        images.append(row)
        if len(images) >= 12:
            break
    return images


def images_for(query: str) -> list[dict]:
    text = clean_query(query)
    if len(text) < 2:
        return []
    return cached(f"img:{text.casefold()}", lambda: gather_images(text))


TATOEBA_LANG = {
    "de": "deu", "fr": "fra", "es": "spa", "ko": "kor", "ja": "jpn",
    "it": "ita", "pt": "por", "ru": "rus", "ar": "ara", "la": "lat",
}
CJK_QUERY = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def mandarin_pinyin(text: str) -> str:
    try:
        from pypinyin import Style, lazy_pinyin
    except ImportError:
        return ""
    pieces = lazy_pinyin(text, style=Style.TONE, errors="default")
    joined = " ".join(pieces)
    joined = re.sub(r"\s+([，。！？、；：,.!?;:])", r"\1", joined)
    joined = re.sub(r"([（(])\s+", r"\1", joined)
    joined = re.sub(r"\s+([）)])", r"\1", joined)
    return re.sub(r"\s+", " ", joined).strip()


def contains_term(text: str, query: str) -> bool:
    if CJK_QUERY.search(query):
        return query in text
    return re.search(rf"(?<!\w){re.escape(query.casefold())}(?!\w)", text.casefold()) is not None


def chinese_fields(sentence: dict) -> tuple[str, str, str]:
    text = plain(sentence.get("text") or "")
    script = sentence.get("script") or ""
    traditional = text if script == "Hant" else ""
    simplified = text if script == "Hans" else ""
    transcribed = ""
    for item in sentence.get("transcriptions") or []:
        value = plain(item.get("text") or "")
        kind = item.get("type") or ""
        item_script = item.get("script") or ""
        if item_script == "Hant" or item.get("lang_tag") == "zh-Hant":
            traditional = value or traditional
        elif item_script == "Hans" or item.get("lang_tag") == "zh-Hans":
            simplified = value or simplified
        elif kind == "transcription" and item_script == "Latn":
            transcribed = plain(html.unescape(item.get("html") or "")) or value or transcribed
    if not traditional:
        traditional = text
    if not simplified:
        simplified = text if script == "Hans" else ""
    pinyin = transcribed or mandarin_pinyin(traditional)
    return traditional, simplified, pinyin


def translation_in(result: dict, lang: str) -> dict | None:
    groups = result.get("translations") or []
    ordered = groups[:1] + groups[1:]
    for group in ordered:
        for item in group or []:
            if item.get("lang") == lang and plain(item.get("text") or ""):
                return item
    return None


def sentence_pair(result: dict, foreign_code: str, gloss_code: str = "cmn") -> dict | None:
    lang = result.get("lang") or ""
    if lang == gloss_code:
        gloss_sentence = result
        foreign = translation_in(result, foreign_code)
    elif lang == foreign_code:
        foreign = result
        gloss_sentence = translation_in(result, gloss_code)
    else:
        return None
    if not foreign or not gloss_sentence:
        return None
    if gloss_code == "eng":
        text = plain(gloss_sentence.get("text") or "")
        traditional, simplified, pinyin = text, text, ""
    else:
        traditional, simplified, pinyin = chinese_fields(gloss_sentence)
    foreign_text = plain(foreign.get("text") or "")
    if not traditional or not foreign_text:
        return None
    return {
        "traditional": traditional,
        "simplified": simplified,
        "pinyin": pinyin,
        "german": foreign_text,
        "url": "https://tatoeba.org/en/sentences/show/" + str(foreign.get("id") or chinese.get("id") or ""),
    }


def reading_query(query: str) -> bool:
    return bool(query) and all("\u3040" <= char <= "\u30ff" or char.isspace() for char in query)


def gather_examples(query: str, dict_lang: str, side: str = "foreign", gloss: str = "zh") -> list[dict]:
    foreign_code = TATOEBA_LANG.get(dict_lang, "deu")
    gloss_code = "eng" if gloss == "en" else "cmn"
    searching_chinese = side == "zh"
    source, target = (gloss_code, foreign_code) if searching_chinese else (foreign_code, gloss_code)
    url = "https://tatoeba.org/en/api_v0/search?" + urllib.parse.urlencode(
        {"from": source, "to": target, "query": query, "orphans": "no", "unapproved": "no"}
    )
    data = get_json(url)
    if not isinstance(data, dict):
        raise RuntimeError("tatoeba")
    found = []
    seen: set[tuple[str, str]] = set()
    allow_reading = reading_query(query)
    for result in data.get("results") or []:
        pair = sentence_pair(result, foreign_code, gloss_code)
        if not pair:
            continue
        haystack = pair["traditional"] if searching_chinese else pair["german"]
        if not allow_reading and not contains_term(haystack, query):
            continue
        key = (pair["traditional"], pair["german"])
        if key in seen:
            continue
        seen.add(key)
        found.append(pair)
    found.sort(key=lambda pair: (len(pair["german"]) < 6, len(pair["german"])))
    return found[:4]


def examples_for(query: str, dict_lang: str = "de", side: str = "", gloss: str = "zh") -> list[dict]:
    text = clean_query(query)
    if len(text) < 1 or dict_lang not in TATOEBA_LANG:
        return []
    if side not in {"zh", "foreign"}:
        side = "foreign" if dict_lang == "ja" or gloss == "en" or not re.search(r"[\u3400-\u9fff]", text) else "zh"
    try:
        return cached(
            f"exs:{dict_lang}:{gloss}:{side}:{text.casefold()}",
            lambda: gather_examples(text, dict_lang, side, gloss),
        )
    except RuntimeError:
        return []


def explain(query: str, dict_lang: str = "de") -> dict:
    text = clean_query(query)
    if not text:
        return {"query": "", "explanations": [], "images": []}
    with ThreadPoolExecutor(max_workers=2) as pool:
        words = pool.submit(lambda: cached(f"ex:{dict_lang}:{text.casefold()}", lambda: explanations_for(text, dict_lang)))
        pictures = pool.submit(images_for, text)
        try:
            explanations = words.result()
        except Exception:
            explanations = []
        try:
            images = pictures.result()
        except Exception:
            images = []
    return {"query": text, "explanations": explanations, "images": images}
