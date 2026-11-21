#!/usr/bin/env python3
"""Import HanDeDict into a local SQLite database."""

from __future__ import annotations

import json
import re
import sqlite3
import urllib.request
from collections import Counter
from pathlib import Path

from dictlib import (
    ARTICLES,
    DOMAINS,
    KNOWN_TAGS,
    SCHEMA,
    STOPWORDS,
    TAG_TO_POS,
    convert_pinyin,
    norm_de,
    norm_py,
)
from languages import ES_ARTICLES, ES_STOP, FR_ARTICLES, FR_STOP, KO_STOP, fold_latin, kana_to_romaji, norm_ja, norm_ko

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
SRC = DATA / "handedict.u8"
DB = DATA / "dictionary.sqlite"
HANDEDICT_URL = "https://raw.githubusercontent.com/gugray/HanDeDict/master/handedict.u8"
ENTRY_RE = re.compile(r"^(\S+)\s+(\S+)\s+\[([^\]]+)\]\s+/(.*)/\s*$")
TAG_RE = re.compile(r"\s*\(([^)]{1,48})\)\s*$")
EXAMPLE_SPLIT = re.compile(r"\s*;\s*(?=Bsp\.:)")
EXAMPLE_RE = re.compile(r"^(\S+)\s+(\S+)\s+--\s*(.+)$", re.S)
NOUN_RE = re.compile(r"[A-ZÄÖÜÀ-Ö][a-zäöüßà-ÿ]+$")
_PROFILE = None

try:
    from pypinyin import Style, lazy_pinyin
except ImportError:
    Style = None
    lazy_pinyin = None


def ensure_source() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    if SRC.exists() and SRC.stat().st_size > 0:
        return
    print("正在下載 HanDeDict…")
    urllib.request.urlretrieve(HANDEDICT_URL, SRC)


def example_pinyin(text: str) -> str:
    if not text or lazy_pinyin is None:
        return ""
    pieces = lazy_pinyin(text, style=Style.TONE, errors="default")
    joined = " ".join(pieces)
    joined = re.sub(r"\s+([，。！？、；：,.!?;:])", r"\1", joined)
    joined = re.sub(r"([（(])\s+", r"\1", joined)
    joined = re.sub(r"\s+([）)])", r"\1", joined)
    return re.sub(r"\s+", " ", joined).strip()


def peel_tags(gloss: str) -> tuple[str, str | None, list[str], list[str], bool]:
    pos_id = None
    domains: list[str] = []
    notes: list[str] = []
    unverified = False
    while True:
        match = TAG_RE.search(gloss)
        if not match:
            break
        tokens = [token.strip() for token in match.group(1).split(",") if token.strip()]
        if not tokens or tokens[0] not in KNOWN_TAGS:
            break
        gloss = gloss[: match.start()].rstrip()
        for token in tokens:
            if token in ("u.E.", "u.E"):
                unverified = True
                continue
            mapped = TAG_TO_POS.get(token)
            if mapped and pos_id is None:
                pos_id = mapped
            if token in DOMAINS:
                if token == "Geo" and pos_id == "place":
                    continue
                label = DOMAINS[token]
                if label not in domains:
                    domains.append(label)
                continue
            if mapped is None and token not in notes and len(token) <= 40:
                notes.append(token)
    gloss = re.sub(r"\s+", " ", gloss).strip(" ,;/")
    return gloss, pos_id, domains[:4], notes[:2], unverified


def split_pieces(gloss: str) -> list[str]:
    pieces: list[str] = []
    buf: list[str] = []
    depth = 0
    for char in gloss:
        if char == "(":
            depth += 1
            buf.append(char)
        elif char == ")":
            depth = max(0, depth - 1)
            buf.append(char)
        elif char in ",;" and depth == 0:
            piece = "".join(buf).strip()
            if piece:
                pieces.append(piece)
            buf = []
        else:
            buf.append(char)
    tail = "".join(buf).strip()
    if tail:
        pieces.append(tail)
    return pieces


def clean_cedict_gloss(gloss: str) -> str:
    gloss = re.sub(r"\bCL:[^/;]*", "", gloss)
    gloss = re.sub(r"\[[A-Za-z0-9: ]{1,24}\]", "", gloss)
    gloss = gloss.replace("|", " ").replace("｜", " ")
    return re.sub(r"\s+", " ", gloss).strip(" ,;/")


def profile_lemma(piece: str, profile: dict) -> tuple[str, str] | None:
    core = piece.strip().strip("!?.…\"'„“”‚‘’«»()（）")
    core = re.sub(r"\([^)]*\)", " ", core)
    core = re.sub(r"（[^）]*）", " ", core)
    core = re.sub(r"\s+", " ", core).strip()
    if not core or re.search(r"[.?!…:]", core) or any(char.isdigit() for char in core):
        return None
    words = core.split()
    articles = profile["articles"]
    norm = profile["norm"]
    if len(words) >= 2 and norm(words[0]) in articles:
        words = words[1:]
        core = " ".join(words)
    if not words or len(words) > 4:
        return None
    key = norm(core)
    if not key or len(key) < 2 or len(key) > 48 or key in profile["stop"]:
        return None
    if not re.search(r"[a-z]", key):
        return None
    return core, key


def lemma_key_for(piece: str) -> tuple[str, str] | None:
    if _PROFILE is not None and _PROFILE["id"] != "ko":
        return profile_lemma(piece, _PROFILE)
    core = piece.strip().strip("!?.…\"'„“”‚‘’«»")
    core = re.sub(r"\s+", " ", core).strip()
    if not core or re.search(r"[.?!…:]", core):
        return None
    words = core.split()
    if not words or len(words) > 4:
        return None
    if len(words) >= 2 and norm_de(words[0]) in ARTICLES:
        words = words[1:]
        core = " ".join(words)
    if not words or len(words) > 4:
        return None
    key = norm_de(core)
    if not key or len(key) < 2 or len(key) > 48 or key in STOPWORDS:
        return None
    if not re.search(r"[a-z]", key):
        return None
    return core, key


def parse_examples(chunks: list[str]) -> list[dict]:
    examples = []
    for raw in chunks:
        text = re.sub(r"^\s*Bsp\.:\s*", "", raw).strip().rstrip(" ;")
        if not text:
            continue
        match = EXAMPLE_RE.match(text)
        if not match:
            examples.append({"t": "", "s": "", "de": re.sub(r"\s+", " ", text), "py": ""})
            continue
        traditional, simplified, german = match.group(1), match.group(2), match.group(3)
        german = re.sub(r"\s+", " ", german).strip(" ;")
        source = simplified or traditional
        examples.append(
            {
                "t": traditional,
                "s": simplified,
                "de": german,
                "py": example_pinyin(source),
            }
        )
    return examples


def parse_sense(raw: str) -> dict | None:
    bits = EXAMPLE_SPLIT.split(raw.strip())
    gloss, pos_id, domains, notes, unverified = peel_tags(bits[0])
    if _PROFILE is not None and _PROFILE.get("clean"):
        gloss = clean_cedict_gloss(gloss)
    examples = parse_examples(bits[1:])
    parts = []
    first_keyed = None
    for piece in split_pieces(gloss):
        linked_items = []
        if _PROFILE is not None and _PROFILE["id"] == "ko":
            for token in re.findall(r"[\uac00-\ud7af]{1,12}", piece):
                if token not in KO_STOP:
                    linked_items.append((token, token))
            linked_items = linked_items[:4]
        else:
            linked = lemma_key_for(piece)
            if linked:
                linked_items = [linked]
        if linked_items:
            for text, key in linked_items:
                parts.append({"text": text, "key": key})
                if first_keyed is None:
                    first_keyed = text
        else:
            cleaned = re.sub(r"\s+", " ", piece).strip(" ,;")
            if cleaned:
                parts.append({"text": cleaned, "key": ""})
    if pos_id is None and first_keyed and NOUN_RE.fullmatch(first_keyed):
        pos_id = "noun"
    if not parts and not examples:
        return None
    return {
        "pos": pos_id or "none",
        "dom": domains,
        "note": notes,
        "ue": 1 if unverified else 0,
        "parts": parts,
        "ex": examples,
    }


def parse_entry(line: str) -> tuple[str, str, str, str, list[dict]] | None:
    match = ENTRY_RE.match(line.strip())
    if not match:
        return None
    traditional, simplified, raw_pinyin, body = match.groups()
    pinyin, plain = convert_pinyin(raw_pinyin)
    senses = []
    for chunk in body.split("/"):
        chunk = chunk.strip()
        if not chunk:
            continue
        sense = parse_sense(chunk)
        if sense:
            senses.append(sense)
    if not senses:
        return None
    return traditional, simplified, pinyin, plain, senses


class Stat:
    def __init__(self) -> None:
        self.forms: Counter[str] = Counter()
        self.pos: Counter[str] = Counter()
        self.words: Counter[tuple[str, str]] = Counter()
        self.n = 0


def choose_form(forms: Counter[str], fallback: str, prefer_lower: bool = False) -> str:
    if not forms:
        return fallback
    best_n = forms.most_common(1)[0][1]
    choices = [word for word, count in forms.items() if count == best_n]

    def rank(word: str) -> tuple:
        if prefer_lower:
            return (0 if word[:1].islower() else 1, len(word), word.lower())
        return (0 if word[:1].isupper() else 1, len(word), word.lower())

    choices.sort(key=rank)
    return choices[0]


def build() -> None:
    ensure_source()
    if DB.exists():
        DB.unlink()
    print("正在匯入詞條…")
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA journal_mode=OFF")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.executescript(
        """
        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE entries (
          id INTEGER PRIMARY KEY,
          traditional TEXT NOT NULL,
          simplified TEXT NOT NULL,
          pinyin TEXT NOT NULL,
          pinyin_plain TEXT NOT NULL,
          senses_json TEXT NOT NULL
        );
        CREATE TABLE lemmas (
          lemma_key TEXT NOT NULL,
          entry_id INTEGER NOT NULL,
          sense_index INTEGER NOT NULL,
          is_primary INTEGER NOT NULL,
          pos_id TEXT NOT NULL
        );
        CREATE TABLE lemma_stats (
          lemma_key TEXT PRIMARY KEY,
          lemma TEXT NOT NULL,
          cnt INTEGER NOT NULL,
          pos_id TEXT NOT NULL,
          preview TEXT NOT NULL
        );
        CREATE VIRTUAL TABLE gloss_fts USING fts5(body, entry_id UNINDEXED);
        """
    )

    stats: dict[str, Stat] = {}
    entry_rows: list[tuple] = []
    lemma_rows: list[tuple] = []
    fts_rows: list[tuple] = []
    seen_links: set[tuple] = set()
    entry_id = 0
    skipped = 0
    example_count = 0
    updated = ""

    def flush() -> None:
        if entry_rows:
            conn.executemany(
                "INSERT INTO entries (id, traditional, simplified, pinyin, pinyin_plain, senses_json) VALUES (?,?,?,?,?,?)",
                entry_rows,
            )
            entry_rows.clear()
        if lemma_rows:
            conn.executemany(
                "INSERT INTO lemmas (lemma_key, entry_id, sense_index, is_primary, pos_id) VALUES (?,?,?,?,?)",
                lemma_rows,
            )
            lemma_rows.clear()
        if fts_rows:
            conn.executemany("INSERT INTO gloss_fts (body, entry_id) VALUES (?,?)", fts_rows)
            fts_rows.clear()

    with SRC.open(encoding="utf-8-sig") as handle:
        for line_no, line in enumerate(handle, 1):
            if line.startswith("#"):
                if "Datenstand:" in line and not updated:
                    match = re.search(r"Datenstand:\s*(\S+)", line)
                    if match:
                        updated = match.group(1)[:10]
                continue
            if not line.strip():
                continue
            parsed = parse_entry(line)
            if not parsed:
                skipped += 1
                continue
            traditional, simplified, pinyin, plain, senses = parsed
            entry_id += 1
            entry_rows.append(
                (
                    entry_id,
                    traditional,
                    simplified,
                    pinyin,
                    plain,
                    json.dumps(senses, ensure_ascii=False, separators=(",", ":")),
                )
            )
            fts_bits: list[str] = []
            for sense_index, sense in enumerate(senses):
                texts = [part["text"] for part in sense["parts"]]
                german_examples = [item["de"] for item in sense["ex"]]
                example_count += len(sense["ex"])
                if texts or german_examples:
                    fts_bits.append(" ".join(texts + german_examples))
                primary_used = False
                for part in sense["parts"]:
                    key = part["key"]
                    if not key:
                        continue
                    is_primary = 0 if primary_used else 1
                    primary_used = True
                    link = (key, entry_id, sense_index)
                    if link in seen_links:
                        continue
                    seen_links.add(link)
                    lemma_rows.append((key, entry_id, sense_index, is_primary, sense["pos"]))
                    stat = stats.get(key)
                    if stat is None:
                        stat = Stat()
                        stats[key] = stat
                    stat.n += 1
                    stat.forms[part["text"]] += 1
                    stat.pos[sense["pos"]] += 1
                    stat.words[(traditional, simplified)] += 5 if sense["ex"] else 1
            folded = norm_de(" ".join(fts_bits))
            if folded:
                fts_rows.append((folded, str(entry_id)))
            if entry_id % 20000 == 0:
                flush()
                print(f"  {entry_id:,} 條", flush=True)

    flush()
    print("正在建立索引…")
    stat_rows = []
    for key, stat in stats.items():
        def preview_key(item: tuple) -> tuple:
            (_trad, simp), score = item
            length = len(simp)
            band = 0 if 2 <= length <= 4 else (1 if length > 4 else 2)
            return (-score, band, length, simp)

        ranked = sorted(stat.words.items(), key=preview_key)
        preview = [{"t": trad, "s": simp} for (trad, simp), _count in ranked[:3]]
        pos_id = stat.pos.most_common(1)[0][0] if stat.pos else "none"
        stat_rows.append(
            (
                key,
                choose_form(stat.forms, key),
                stat.n,
                pos_id,
                json.dumps(preview, ensure_ascii=False, separators=(",", ":")),
            )
        )
    conn.executemany(
        "INSERT INTO lemma_stats (lemma_key, lemma, cnt, pos_id, preview) VALUES (?,?,?,?,?)",
        stat_rows,
    )
    conn.executescript(
        """
        CREATE INDEX idx_lemmas_key ON lemmas(lemma_key, is_primary DESC, entry_id);
        CREATE INDEX idx_entries_simp ON entries(simplified);
        CREATE INDEX idx_entries_trad ON entries(traditional);
        CREATE INDEX idx_entries_py ON entries(pinyin_plain);
        """
    )
    meta = {
        "schema": SCHEMA,
        "entries": str(entry_id),
        "lemmas": str(len(stats)),
        "updated": updated,
        "source": "HanDeDict",
        "license": "CC BY-SA 3.0",
        "url": "https://handedict.zydeo.net/",
        "examples": str(example_count),
    }
    conn.executemany("INSERT INTO meta (key, value) VALUES (?,?)", meta.items())
    conn.commit()
    conn.execute("ANALYZE")
    conn.close()
    print(
        f"完成：{entry_id:,} 條詞目，{len(stats):,} 個德文詞，{example_count:,} 個例句。略過 {skipped} 行。"
    )


def store_records(db_path: Path, records, meta: dict, norm, prefer_lower: bool = False) -> None:
    global _PROFILE
    if db_path.exists():
        db_path.unlink()
    print(f"正在匯入 {meta['source']}…")
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=OFF")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.executescript(
        """
        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE entries (
          id INTEGER PRIMARY KEY,
          traditional TEXT NOT NULL,
          simplified TEXT NOT NULL,
          pinyin TEXT NOT NULL,
          pinyin_plain TEXT NOT NULL,
          senses_json TEXT NOT NULL
        );
        CREATE TABLE lemmas (
          lemma_key TEXT NOT NULL,
          entry_id INTEGER NOT NULL,
          sense_index INTEGER NOT NULL,
          is_primary INTEGER NOT NULL,
          pos_id TEXT NOT NULL
        );
        CREATE TABLE lemma_stats (
          lemma_key TEXT PRIMARY KEY,
          lemma TEXT NOT NULL,
          cnt INTEGER NOT NULL,
          pos_id TEXT NOT NULL,
          preview TEXT NOT NULL
        );
        CREATE VIRTUAL TABLE gloss_fts USING fts5(body, entry_id UNINDEXED);
        """
    )
    stats: dict[str, Stat] = {}
    entry_rows: list[tuple] = []
    lemma_rows: list[tuple] = []
    fts_rows: list[tuple] = []
    seen_links: set[tuple] = set()
    entry_id = 0
    example_count = 0

    def flush() -> None:
        if entry_rows:
            conn.executemany(
                "INSERT INTO entries (id, traditional, simplified, pinyin, pinyin_plain, senses_json) VALUES (?,?,?,?,?,?)",
                entry_rows,
            )
            entry_rows.clear()
        if lemma_rows:
            conn.executemany(
                "INSERT INTO lemmas (lemma_key, entry_id, sense_index, is_primary, pos_id) VALUES (?,?,?,?,?)",
                lemma_rows,
            )
            lemma_rows.clear()
        if fts_rows:
            conn.executemany("INSERT INTO gloss_fts (body, entry_id) VALUES (?,?)", fts_rows)
            fts_rows.clear()

    for traditional, simplified, pinyin, plain, senses in records:
        entry_id += 1
        entry_rows.append(
            (entry_id, traditional, simplified, pinyin, plain, json.dumps(senses, ensure_ascii=False, separators=(",", ":")))
        )
        fts_bits: list[str] = []
        for sense_index, sense in enumerate(senses):
            texts = [part["text"] for part in sense["parts"]]
            if texts:
                fts_bits.append(" ".join(texts))
            primary_used = False
            for part in sense["parts"]:
                key = part["key"]
                if not key:
                    continue
                is_primary = 0 if primary_used else 1
                primary_used = True
                link = (key, entry_id, sense_index)
                if link in seen_links:
                    continue
                seen_links.add(link)
                lemma_rows.append((key, entry_id, sense_index, is_primary, sense["pos"]))
                stat = stats.get(key)
                if stat is None:
                    stat = Stat()
                    stats[key] = stat
                stat.n += 1
                stat.forms[part["text"]] += 1
                stat.pos[sense["pos"]] += 1
                stat.words[(traditional, simplified)] += 5 if sense["ex"] else 1
        folded = norm(" ".join(fts_bits))
        if folded:
            fts_rows.append((folded, str(entry_id)))
        if entry_id % 20000 == 0:
            flush()
            print(f"  {entry_id:,} 條", flush=True)
    flush()
    print("正在建立索引…")
    stat_rows = []
    for key, stat in stats.items():
        def preview_key(item: tuple) -> tuple:
            (_trad, simp), score = item
            length = len(simp)
            band = 0 if 2 <= length <= 4 else (1 if length > 4 else 2)
            return (-score, band, length, simp)

        ranked = sorted(stat.words.items(), key=preview_key)
        preview = [{"t": trad, "s": simp} for (trad, simp), _count in ranked[:3]]
        pos_id = stat.pos.most_common(1)[0][0] if stat.pos else "none"
        stat_rows.append((key, choose_form(stat.forms, key, prefer_lower), stat.n, pos_id, json.dumps(preview, ensure_ascii=False, separators=(",", ":"))))
    conn.executemany(
        "INSERT INTO lemma_stats (lemma_key, lemma, cnt, pos_id, preview) VALUES (?,?,?,?,?)",
        stat_rows,
    )
    conn.executescript(
        """
        CREATE INDEX idx_lemmas_key ON lemmas(lemma_key, is_primary DESC, entry_id);
        CREATE INDEX idx_entries_simp ON entries(simplified);
        CREATE INDEX idx_entries_trad ON entries(traditional);
        CREATE INDEX idx_entries_py ON entries(pinyin_plain);
        """
    )
    meta = {"schema": SCHEMA, "entries": str(entry_id), "lemmas": str(len(stats)), "examples": str(example_count), **meta}
    conn.executemany("INSERT INTO meta (key, value) VALUES (?,?)", meta.items())
    conn.commit()
    conn.execute("ANALYZE")
    conn.close()
    print(f"完成：{entry_id:,} 條詞目，{len(stats):,} 個詞。")


def cedict_records(path: Path):
    skipped = 0
    with path.open(encoding="utf-8-sig") as handle:
        for line in handle:
            if not line.strip() or line.startswith("#"):
                continue
            parsed = parse_entry(line)
            if not parsed:
                skipped += 1
                continue
            yield parsed
    print(f"略過 {skipped} 行。")


def korean_records():
    import tarfile

    folder = DATA / "ko-src"
    words_path = folder / "zh_words.tsv"
    senses_path = folder / "zh_senses.tsv"
    if not words_path.exists() or not senses_path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        with tarfile.open(DATA / "hanjadict.tsv.tar.gz") as archive:
            for member in archive.getmembers():
                name = Path(member.name).name
                if name in {"zh_words.tsv", "zh_senses.tsv"}:
                    member.name = name
                    archive.extract(member, folder)
    words = {}
    for line in words_path.read_text(encoding="utf-8").splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) < 5:
            continue
        words[cols[0]] = cols
    grouped: dict[str, list[str]] = {}
    for line in senses_path.read_text(encoding="utf-8").splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) < 3 or not cols[2] or cols[2].startswith("양사"):
            continue
        grouped.setdefault(cols[0], []).append(cols[2].replace("/", "／"))
    for word_id, glosses in grouped.items():
        cols = words.get(word_id)
        if not cols:
            continue
        if " " in cols[1] or " " in cols[2]:
            continue
        body = "/".join(glosses)
        raw_py = cols[4] or cols[3] or "x"
        parsed = parse_entry(f"{cols[2]} {cols[1]} [{raw_py}] /{body}/")
        if parsed:
            yield parsed


def japanese_reading(obj: dict) -> str:
    for form in obj.get("forms") or []:
        ruby = form.get("ruby") or []
        if ruby and all(isinstance(pair, list) and len(pair) == 2 and pair[1] for pair in ruby):
            return "".join(pair[1] for pair in ruby)
    for sound in obj.get("sounds") or []:
        other = sound.get("other") or ""
        if re.search(r"[\u3040-\u30ff]", other):
            return re.split(r"[;,]", other)[0].strip()
    return ""


def japanese_records():
    import gzip

    pos_map = {
        "noun": "noun", "verb": "verb", "adj": "adj", "adv": "adv", "pron": "pron",
        "num": "num", "intj": "intj", "name": "name", "conj": "conj", "particle": "other",
        "counter": "mw", "prefix": "prefix", "suffix": "other", "phrase": "phrase",
    }
    path = DATA / "dictionary.jsonl.gz"
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            obj = json.loads(line)
            word = (obj.get("word") or "").strip()
            if not word:
                continue
            glosses = []
            for sense in obj.get("senses") or []:
                for gloss in sense.get("glosses") or []:
                    text = re.sub(r"\s+", " ", gloss).strip()
                    if text and text not in glosses:
                        glosses.append(text[:180])
                    if len(glosses) >= 4:
                        break
            if not glosses:
                continue
            reading = japanese_reading(obj)
            word_key = norm_ja(word)
            parts = []
            if word_key:
                parts.append({"text": word, "key": word_key})
            read_key = norm_ja(reading) if reading else ""
            if read_key and read_key != word_key:
                parts.append({"text": reading, "key": read_key})
            romaji = kana_to_romaji(reading or word)
            if romaji and romaji not in {word_key, read_key} and re.search(r"[a-z]", romaji):
                parts.append({"text": romaji, "key": romaji})
            if not parts:
                continue
            pos_id = pos_map.get(obj.get("pos") or "", "none")
            for gloss in glosses:
                pinyin = example_pinyin(gloss)
                sense = {"pos": pos_id, "dom": [], "note": [], "ue": 0, "parts": parts, "ex": []}
                yield gloss, gloss, pinyin, norm_py(pinyin), [sense]


def build_lang(lang: str) -> None:
    global _PROFILE
    if lang == "fr":
        _PROFILE = {"id": "fr", "clean": True, "articles": FR_ARTICLES, "stop": FR_STOP, "norm": fold_latin}
        store_records(
            DATA / "fr.sqlite",
            cedict_records(DATA / "cfdict.u8"),
            {"updated": "2024-12-14", "source": "CFDICT", "license": "CC BY-SA 3.0", "url": "https://chine.in/mandarin/dictionnaire/CFDICT/"},
            fold_latin,
            True,
        )
    elif lang == "es":
        _PROFILE = {"id": "es", "clean": True, "articles": ES_ARTICLES, "stop": ES_STOP, "norm": fold_latin}
        store_records(
            DATA / "es.sqlite",
            cedict_records(DATA / "cedict_es.u8"),
            {"updated": "2026-08-07", "source": "CC-CEDICT 西班牙文", "license": "CC BY-SA 4.0", "url": "https://github.com/jmjm93/cedict-translations"},
            fold_latin,
            True,
        )
    elif lang == "ko":
        _PROFILE = {"id": "ko", "clean": False, "articles": set(), "stop": KO_STOP, "norm": norm_ko}
        store_records(
            DATA / "ko.sqlite",
            korean_records(),
            {"updated": "2026-10-22", "source": "CC-CEDICT 韓文對照", "license": "CC BY-SA 4.0", "url": "https://github.com/ongocompany/hanjadict-data"},
            norm_ko,
            True,
        )
    elif lang == "ja":
        _PROFILE = None
        store_records(
            DATA / "ja.sqlite",
            japanese_records(),
            {"updated": "2026-10-01", "source": "中文維基詞典", "license": "CC BY-SA 4.0", "url": "https://kaikki.org/zhwiktionary/"},
            norm_ja,
            True,
        )
    else:
        raise SystemExit(f"未知語言 {lang}")
    _PROFILE = None


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        for code in sys.argv[1:]:
            build_lang(code)
    else:
        build()
