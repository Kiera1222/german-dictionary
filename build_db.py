#!/usr/bin/env python3
"""Import HanDeDict into a local SQLite database."""

from __future__ import annotations

import json
import re
import sqlite3
import urllib.parse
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
from languages import (
    AR_STOP,
    ES_ARTICLES,
    ES_STOP,
    FR_ARTICLES,
    FR_STOP,
    IT_ARTICLES,
    IT_STOP,
    KO_STOP,
    LA_STOP,
    PT_ARTICLES,
    PT_STOP,
    RU_STOP,
    fold_latin,
    kana_to_romaji,
    norm_ar,
    norm_ja,
    norm_ko,
    norm_ru,
)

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
                weight = sense.get("rank")
                if not isinstance(weight, int) or weight <= 0:
                    weight = 5 if sense["ex"] else 1
                stat.words[(traditional, simplified)] += weight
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


_POS_FROM_LABEL = {
    "名詞": "noun", "名词": "noun",
    "動詞": "verb", "动词": "verb",
    "形容詞": "adj", "形容词": "adj",
    "副詞": "adv", "副词": "adv",
    "介詞": "prep", "介词": "prep",
    "連詞": "conj", "连词": "conj",
    "代詞": "pron", "代词": "pron",
    "數詞": "num", "数词": "num",
    "量詞": "mw", "量词": "mw",
    "感嘆詞": "intj", "叹词": "intj",
    "短語": "phrase", "短语": "phrase",
    "專有名詞": "name", "专有名词": "name",
    "前綴": "prefix", "前缀": "prefix",
    "釋義": "noun", "释义": "noun",
}


def chinese_head(text: str) -> str:
    text = urllib.parse.unquote(text or "").strip()
    text = re.split(r"[/／|]", text)[0].strip()
    chars = re.findall(r"[\u3400-\u9fff]", text)
    if not chars or len(chars) > 8:
        return ""
    compact = re.sub(r"\s+", "", text)
    if len(chars) < len(compact) - 1:
        return ""
    return "".join(chars)


def foreign_parts(text: str, norm, articles: set[str], stop: set[str], script: str) -> list[tuple[str, str]]:
    found = []
    seen: set[str] = set()
    for raw in (text or "").split("|"):
        piece = raw.strip().strip("!?.…\"'„“”‚‘’«»()（）")
        piece = piece.replace("'", "").replace("’", "").replace("ʼ", "")
        piece = re.sub(r"\([^)]*\)", " ", piece)
        piece = re.sub(r"（[^）]*）", " ", piece)
        piece = re.sub(r"\s+", " ", piece).strip(" ,;/").strip("-‐‑–—")
        if not piece or re.search(r"[.?!…:/\\]", piece) or any(char.isdigit() for char in piece):
            continue
        words = piece.split()
        if len(words) >= 2 and norm(words[0]) in articles:
            words = words[1:]
            piece = " ".join(words)
        if not words or len(words) > 4:
            continue
        key = norm(piece)
        minimum = 1 if script in {"hangul", "japanese"} else 2
        if not key or len(key) < minimum or len(key) > 48 or key in stop or key in seen:
            continue
        if script == "latin" and not re.search(r"[a-z]", key):
            continue
        if script == "hangul" and not re.search(r"[\uac00-\ud7af]", key):
            continue
        if script == "japanese" and not re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", key):
            continue
        if script == "cyrillic" and (len(key) < 3 or not re.search(r"[\u0400-\u04ff]", key)):
            continue
        if script == "arabic" and not re.search(r"[\u0621-\u064a]", key):
            continue
        seen.add(key)
        found.append((piece, key))
        if len(found) >= 8:
            break
    return found


def pack_bilingual(rows, english: bool = False) -> list[tuple]:
    zhconv = None
    if not english:
        try:
            import zhconv as zhconv_mod
        except ImportError as exc:
            raise SystemExit("需要 zhconv 才能把詞目轉成繁體。請在 .venv 執行 pip install zhconv") from exc
        zhconv = zhconv_mod
    by_word: dict[str, dict] = {}
    for foreign, key, pos, gloss, score in rows:
        if english:
            traditional = gloss.strip()
            simplified = traditional.casefold()
            group = simplified
        else:
            traditional = zhconv.convert(gloss, "zh-hant")
            simplified = zhconv.convert(gloss, "zh-hans")
            group = traditional
        bucket = by_word.setdefault(group, {"traditional": traditional, "simplified": simplified, "senses": {}, "rank": 1})
        bucket["rank"] = max(bucket["rank"], score)
        parts = bucket["senses"].setdefault(pos or "none", {})
        parts.setdefault(key, foreign)
    packed = []
    for bucket in by_word.values():
        traditional = bucket["traditional"]
        simplified = bucket["simplified"]
        senses = bucket["senses"]
        pinyin = "" if english else example_pinyin(simplified or traditional)
        sense_list = []
        for pos, parts in senses.items():
            items = [{"text": text, "key": key} for key, text in list(parts.items())[:8]]
            if items:
                sense_list.append({"pos": pos, "dom": [], "note": [], "ue": 0, "parts": items, "ex": [], "rank": bucket["rank"]})
        if sense_list:
            packed.append((traditional, simplified, pinyin, norm_py(pinyin), sense_list))
    return packed


def wikdict_rows(code: str, norm, articles: set[str], stop: set[str], script: str):
    path = DATA / "wikdict" / f"zh-{code}.sqlite3"
    if not path.exists():
        raise SystemExit(f"缺少 {path}")
    conn = sqlite3.connect(path)
    label = re.compile(r"__([^_]+)__")
    query = "SELECT written_rep, trans_list, lexentry, score FROM translation ORDER BY COALESCE(score, 0) DESC"
    for written, trans_list, lexentry, score in conn.execute(query):
        pieces = [piece.strip() for piece in (trans_list or "").split("|") if piece.strip()]
        if script == "cyrillic" and len(pieces) > 3:
            continue
        chinese = chinese_head(written or "")
        if not chinese:
            continue
        try:
            rank = max(1, int(round(float(score or 0))))
        except (TypeError, ValueError):
            rank = 1
        match = label.search(lexentry or "")
        pos = _POS_FROM_LABEL.get(match.group(1), "none") if match else "none"
        for text, key in foreign_parts(trans_list or "", norm, articles, stop, script):
            yield text, key, pos, chinese, rank
    conn.close()


def arabic_rows():
    path = DATA / "kaikki-en.jsonl.gz"
    if not path.exists():
        raise SystemExit(f"缺少 {path}")
    import gzip

    def heads(word: str) -> list[str]:
        word = re.sub(r"\([^)]*\)", " ", word or "")
        word = re.sub(r"（[^）]*）", " ", word)
        found = []
        for part in re.split(r"[/,;；、]", word):
            head = chinese_head(part)
            if head and head not in found:
                found.append(head)
            if len(found) >= 3:
                break
        return found

    def arabic_word(word: str) -> str:
        word = re.sub(r"\([^)]*\)", " ", word or "")
        word = re.split(r"[,;，；/]", word)[0].strip()
        if not word or len(word) > 32 or not re.search(r"[\u0600-\u06ff]", word):
            return ""
        if re.search(r"[A-Za-z\u3400-\u9fff]", word):
            return ""
        return word

    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for index, line in enumerate(handle, start=1):
            if index % 250000 == 0:
                print(f"  已掃描 {index:,} 條英文詞目", flush=True)
            if '"code": "ar"' not in line or '"code": "zh"' not in line and '"code": "cmn"' not in line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            buckets = []
            if obj.get("translations"):
                buckets.append(obj["translations"])
            for sense in obj.get("senses") or []:
                if sense.get("translations"):
                    buckets.append(sense["translations"])
            for bucket in buckets:
                chinese: list[str] = []
                arabic: list[str] = []
                for item in bucket:
                    if not isinstance(item, dict):
                        continue
                    tags = " ".join(str(tag) for tag in (item.get("tags") or []))
                    if "translit" in tags.lower():
                        continue
                    code = (item.get("code") or "").lower()
                    word = item.get("word") or ""
                    if code in {"zh", "cmn", "zh-hant", "zh-hans"}:
                        chinese.extend(heads(word))
                    elif code == "ar":
                        head = arabic_word(word)
                        if head:
                            arabic.append(head)
                seen_ar: set[str] = set()
                for foreign in arabic[:4]:
                    key = norm_ar(foreign)
                    if not key or key in AR_STOP or key in seen_ar or len(key) < 2:
                        continue
                    seen_ar.add(key)
                    for gloss in chinese[:3]:
                        yield foreign, key, "noun", gloss, 1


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
    elif lang == "it":
        _PROFILE = None
        store_records(
            DATA / "it.sqlite",
            pack_bilingual(wikdict_rows("it", fold_latin, IT_ARTICLES, IT_STOP, "latin")),
            {"updated": "2026-06-23", "source": "WikDict／維基詞典", "license": "CC BY-SA 4.0", "url": "https://www.wikdict.com/"},
            fold_latin,
            True,
        )
    elif lang == "pt":
        _PROFILE = None
        store_records(
            DATA / "pt.sqlite",
            pack_bilingual(wikdict_rows("pt", fold_latin, PT_ARTICLES, PT_STOP, "latin")),
            {"updated": "2026-06-23", "source": "WikDict／維基詞典", "license": "CC BY-SA 4.0", "url": "https://www.wikdict.com/"},
            fold_latin,
            True,
        )
    elif lang == "ru":
        _PROFILE = None
        store_records(
            DATA / "ru.sqlite",
            pack_bilingual(wikdict_rows("ru", norm_ru, set(), RU_STOP, "cyrillic")),
            {"updated": "2026-06-23", "source": "WikDict／維基詞典", "license": "CC BY-SA 4.0", "url": "https://www.wikdict.com/"},
            norm_ru,
            True,
        )
    elif lang == "la":
        _PROFILE = None
        store_records(
            DATA / "la.sqlite",
            pack_bilingual(wikdict_rows("la", fold_latin, set(), LA_STOP, "latin")),
            {"updated": "2026-06-23", "source": "WikDict／維基詞典", "license": "CC BY-SA 4.0", "url": "https://www.wikdict.com/"},
            fold_latin,
            True,
        )
    elif lang == "ar":
        _PROFILE = None
        store_records(
            DATA / "ar.sqlite",
            pack_bilingual(arabic_rows()),
            {"updated": "2026-10-30", "source": "英文維基詞典的中阿對譯", "license": "CC BY-SA 4.0", "url": "https://kaikki.org/dictionary/English/"},
            norm_ar,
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


EN_POS = {
    "noun": "noun", "verb": "verb", "adj": "adj", "adv": "adv", "prep": "prep",
    "conj": "conj", "pron": "pron", "name": "name", "phrase": "phrase", "intj": "intj",
    "num": "num", "particle": "other", "det": "other", "article": "other",
}
EN_PROFILE = {
    "de": (norm_de, ARTICLES, STOPWORDS, "latin"),
    "fr": (fold_latin, FR_ARTICLES, FR_STOP, "latin"),
    "es": (fold_latin, ES_ARTICLES, ES_STOP, "latin"),
    "it": (fold_latin, IT_ARTICLES, IT_STOP, "latin"),
    "pt": (fold_latin, PT_ARTICLES, PT_STOP, "latin"),
    "ru": (norm_ru, set(), RU_STOP, "cyrillic"),
    "ar": (norm_ar, set(), AR_STOP, "arabic"),
    "la": (fold_latin, set(), LA_STOP, "latin"),
    "ko": (norm_ko, set(), KO_STOP, "hangul"),
    "ja": (norm_ja, set(), set(), "japanese"),
}
EN_META = {"updated": "2026-10-30", "source": "英文維基詞典", "license": "CC BY-SA 4.0", "url": "https://kaikki.org/dictionary/English/"}


def english_gloss(word: str) -> str:
    word = re.sub(r"\([^)]*\)", " ", word or "")
    word = re.sub(r"（[^）]*）", " ", word)
    word = re.split(r"[,;，；]", word)[0]
    word = re.sub(r"\s+", " ", word).strip(" .,:;/'\"-")
    if not word or len(word) > 40 or any(char.isdigit() for char in word):
        return ""
    if not re.search(r"[A-Za-z]", word):
        return ""
    if re.search(r"[\u3400-\u9fff\u0400-\u04ff\u0600-\u06ff\u3040-\u30ff\uac00-\ud7af]", word):
        return ""
    if len(word.split()) > 4:
        return ""
    return word


def english_rows(langs: list[str]):
    path = DATA / "kaikki-en.jsonl.gz"
    if not path.exists():
        raise SystemExit(f"缺少 {path}")
    import gzip

    found = {code: [] for code in langs}
    needles = tuple(f'"code": "{code}"' for code in langs)
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for index, line in enumerate(handle, start=1):
            if index % 250000 == 0:
                print(f"  已掃描 {index:,} 條英文詞目", flush=True)
            if not any(needle in line for needle in needles):
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            gloss = english_gloss(obj.get("word") or "")
            if not gloss:
                continue
            pos = EN_POS.get(obj.get("pos") or "", "none")
            rank = max(1, 48 - len(gloss))
            buckets = []
            if obj.get("translations"):
                buckets.append(obj["translations"])
            for sense in obj.get("senses") or []:
                if sense.get("translations"):
                    buckets.append(sense["translations"])
            for bucket in buckets:
                grouped: dict[str, list[str]] = {code: [] for code in langs}
                for item in bucket:
                    if not isinstance(item, dict):
                        continue
                    tags = " ".join(str(tag) for tag in (item.get("tags") or []))
                    if "translit" in tags.lower():
                        continue
                    code = (item.get("code") or "").lower()
                    if code not in grouped:
                        continue
                    word = item.get("word") or ""
                    if word:
                        grouped[code].append(word)
                for code, words in grouped.items():
                    if not words:
                        continue
                    norm, articles, stop, script = EN_PROFILE[code]
                    text = " | ".join(words[:6])
                    for foreign, key in foreign_parts(text, norm, articles, stop, script):
                        found[code].append((foreign, key, pos, gloss, rank))
    return found


def build_english(langs: list[str] | None = None) -> None:
    global _PROFILE
    selected = langs or list(EN_PROFILE)
    unknown = [code for code in selected if code not in EN_PROFILE]
    if unknown:
        raise SystemExit(f"未知語言 {' '.join(unknown)}")
    print("正在從英文維基詞典取出各語言對譯…")
    rows = english_rows(selected)
    _PROFILE = None
    for code in selected:
        norm = EN_PROFILE[code][0]
        store_records(DATA / f"en-{code}.sqlite", pack_bilingual(rows[code], english=True), EN_META, norm, True)
        rows[code] = []


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--english":
        build_english(sys.argv[2:] or None)
    elif len(sys.argv) > 1:
        for code in sys.argv[1:]:
            build_lang(code)
    else:
        build()
