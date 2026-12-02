#!/usr/bin/env python3
"""Desktop German–Chinese dictionary."""

from __future__ import annotations

import contextvars
import json
import re
import sqlite3
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from accounts import allows, account_for_token, init_db, login, logout, purchase, register
from dictlib import POS_BY_ID, SCHEMA, is_pinyin, norm_py, prefix_hi, syllables, zh_syllables
from languages import LANGS, ORDER, norm_foreign, norm_ja
from websearch import examples_for, explain, images_for

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
DATA = ROOT / "data"
DB = DATA / "dictionary.sqlite"
HOST = "127.0.0.1"
PORT = 8765
_LANG = contextvars.ContextVar("dict_lang", default="de")
_GLOSS = contextvars.ContextVar("dict_gloss", default="zh")

TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
}


def active() -> str:
    lang = _LANG.get()
    return lang if lang in LANGS else "de"


def gloss() -> str:
    return "en" if _GLOSS.get() == "en" else "zh"


def db_path(lang: str | None = None) -> Path:
    lang = lang or active()
    if gloss() == "en":
        return DATA / f"en-{lang}.sqlite"
    if lang == "de":
        return DB
    return DATA / f"{lang}.sqlite"


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    return conn


def ready(lang: str | None = None) -> bool:
    path = db_path(lang or active())
    if not path.exists():
        return False
    try:
        conn = sqlite3.connect(path)
        row = conn.execute("SELECT value FROM meta WHERE key='schema'").fetchone()
        conn.close()
        return bool(row and row[0] == SCHEMA)
    except sqlite3.Error:
        return False


def ensure_db(lang: str | None = None) -> None:
    lang = lang or active()
    if ready(lang):
        return
    target = "英" if gloss() == "en" else "漢"
    print(f"正在匯入{LANGS[lang]['seal']}{target}字典，第一次需要稍等…")
    if gloss() == "en":
        subprocess.check_call([sys.executable, str(ROOT / "build_db.py"), "--english", lang])
    elif lang == "de":
        subprocess.check_call([sys.executable, str(ROOT / "build_db.py")])
    else:
        subprocess.check_call([sys.executable, str(ROOT / "build_db.py"), lang])


def loads(raw: str):
    return json.loads(raw) if raw else []


def pos_info(pos_id: str | None) -> dict:
    return POS_BY_ID.get(pos_id or "none", POS_BY_ID["none"])


def expand_sense(sense: dict) -> dict:
    return {
        "pos": pos_info(sense.get("pos")),
        "domains": sense.get("dom") or [],
        "notes": sense.get("note") or [],
        "unverified": bool(sense.get("ue")),
        "parts": [
            {"text": part.get("text") or "", "key": part.get("key") or ""}
            for part in (sense.get("parts") or [])
            if part.get("text")
        ],
        "examples": sense.get("ex") or [],
        "rank": sense.get("rank") or 0,
    }


def short_gloss(senses_json: str) -> str:
    try:
        senses = json.loads(senses_json)
    except json.JSONDecodeError:
        return ""
    texts: list[str] = []
    for sense in senses:
        for part in sense.get("parts") or []:
            text = part.get("text") or ""
            if text:
                texts.append(text)
            if len(texts) >= 3:
                return " · ".join(texts)
        if texts:
            break
    return " · ".join(texts[:3])


def entry_brief(row: sqlite3.Row, exact: bool) -> dict:
    return {
        "id": row["id"],
        "traditional": row["traditional"],
        "simplified": row["simplified"],
        "pinyin": row["pinyin"],
        "gloss": short_gloss(row["senses_json"]),
        "exact": exact,
    }


def search_column(conn: sqlite3.Connection, column: str, query: str, limit: int) -> list[dict]:
    if column not in {"simplified", "traditional", "pinyin_plain"} or not query:
        return []
    rows = conn.execute(
        f"""
        SELECT id, traditional, simplified, pinyin, pinyin_plain, senses_json
        FROM entries
        WHERE {column} >= ? AND {column} < ?
        ORDER BY CASE WHEN {column} = ? THEN 0 ELSE 1 END,
                 length(simplified) ASC, simplified ASC
        LIMIT ?
        """,
        (query, prefix_hi(query), query, limit),
    ).fetchall()
    return [entry_brief(row, row[column] == query) for row in rows]


def merge_entries(groups: list[list[dict]], limit: int) -> list[dict]:
    seen: set[int] = set()
    merged: list[dict] = []
    for group in groups:
        for item in group:
            if item["id"] in seen:
                continue
            seen.add(item["id"])
            merged.append(item)
    merged.sort(key=lambda item: (0 if item["exact"] else 1, len(item["simplified"]), item["simplified"], item["id"]))
    return merged[:limit]


def search_lemmas(conn: sqlite3.Connection, key: str, limit: int = 40) -> list[dict]:
    if not key:
        return []
    rows = conn.execute(
        """
        SELECT lemma, lemma_key, cnt, pos_id, preview
        FROM lemma_stats
        WHERE lemma_key >= ? AND lemma_key < ?
        ORDER BY CASE WHEN lemma_key = ? THEN 0 ELSE 1 END,
                 cnt DESC, length(lemma_key) ASC, lemma ASC
        LIMIT ?
        """,
        (key, prefix_hi(key), key, limit),
    ).fetchall()
    results = []
    for row in rows:
        results.append(
            {
                "lemma": row["lemma"],
                "key": row["lemma_key"],
                "count": row["cnt"],
                "pos": pos_info(row["pos_id"]),
                "preview": loads(row["preview"]),
                "exact": row["lemma_key"] == key,
            }
        )
    return results


def search_fulltext(conn: sqlite3.Connection, key: str, limit: int = 12) -> list[dict]:
    parts = [part for part in key.split() if len(part) >= 3][:4]
    if not parts:
        return []
    expr = " AND ".join(f'"{part}"*' for part in parts)
    try:
        rows = conn.execute(
            "SELECT entry_id FROM gloss_fts WHERE gloss_fts MATCH ? ORDER BY rank LIMIT 40",
            (expr,),
        ).fetchall()
    except sqlite3.OperationalError:
        return []
    ids: list[int] = []
    for row in rows:
        try:
            entry_id = int(row["entry_id"])
        except (TypeError, ValueError):
            continue
        if entry_id not in ids:
            ids.append(entry_id)
        if len(ids) >= limit:
            break
    if not ids:
        return []
    placeholders = ",".join("?" for _ in ids)
    found = conn.execute(
        f"""
        SELECT id, traditional, simplified, pinyin, pinyin_plain, senses_json
        FROM entries WHERE id IN ({placeholders})
        """,
        ids,
    ).fetchall()
    by_id = {row["id"]: row for row in found}
    return [entry_brief(by_id[entry_id], False) for entry_id in ids if entry_id in by_id]


def has_cjk(text: str) -> bool:
    return bool(re.search(r"[\u3400-\u9fff]", text))


def cjk_only(text: str) -> str:
    return "".join(re.findall(r"[\u3400-\u9fff]", text))


def has_hangul(text: str) -> bool:
    return bool(re.search(r"[\uac00-\ud7af]", text))


def has_kana(text: str) -> bool:
    return bool(re.search(r"[\u3040-\u30ff]", text))


def has_cyrillic(text: str) -> bool:
    return bool(re.search(r"[\u0400-\u04ff]", text))


def has_arabic(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06ff]", text))


def search(query: str) -> dict:
    query = query.strip()[:80]
    payload = {"query": query, "lemmas": [], "entries": [], "pinyin": [], "fulltext": []}
    if not query:
        return payload
    lang = active()
    with connect() as conn:
        if has_hangul(query) and lang == "ko":
            payload["lemmas"] = search_lemmas(conn, norm_foreign(lang, query))
            return payload
        if has_kana(query) and lang == "ja":
            payload["lemmas"] = search_lemmas(conn, norm_ja(query))
            return payload
        if has_cyrillic(query) and lang == "ru":
            payload["lemmas"] = search_lemmas(conn, norm_foreign(lang, query))
            return payload
        if has_arabic(query) and lang == "ar":
            payload["lemmas"] = search_lemmas(conn, norm_foreign(lang, query))
            return payload
        if has_cjk(query):
            text = cjk_only(query)
            if gloss() == "en":
                if lang in {"ja", "ko"}:
                    payload["lemmas"] = search_lemmas(conn, norm_foreign(lang, text))
                return payload
            payload["entries"] = merge_entries(
                [
                    search_column(conn, "simplified", text, 40),
                    search_column(conn, "traditional", text, 40),
                ],
                40,
            )
            if lang in {"ja", "ko"}:
                payload["lemmas"] = search_lemmas(conn, norm_foreign(lang, text))
            return payload
        key = norm_foreign(lang, query)
        payload["lemmas"] = search_lemmas(conn, key)
        if gloss() == "en":
            payload["entries"] = search_column(conn, "simplified", query.casefold(), 40)
        else:
            py = norm_py(query)
            if is_pinyin(query) and lang != "ja":
                payload["pinyin"] = search_column(conn, "pinyin_plain", py, 16)
        if not payload["lemmas"] and not payload["entries"] and len(key) >= 3:
            payload["fulltext"] = search_fulltext(conn, key)
    return payload


def collect_examples(items: list[dict], mark_german: str = "") -> list[dict]:
    examples = []
    seen: set[tuple[str, str]] = set()
    for item in items:
        for raw in item.get("examples") or []:
            traditional = raw.get("t") or ""
            simplified = raw.get("s") or ""
            german = raw.get("de") or ""
            key = (simplified or traditional, german)
            if not german or key in seen:
                continue
            seen.add(key)
            examples.append(
                {
                    "traditional": traditional,
                    "simplified": simplified,
                    "german": german,
                    "pinyin": raw.get("py") or "",
                    "markTraditional": item.get("traditional") or "",
                    "markSimplified": item.get("simplified") or "",
                    "markGerman": mark_german,
                }
            )
            if len(examples) >= 8:
                return examples
    return examples


def lemma_article(query: str) -> dict | None:
    key = norm_foreign(active(), query)
    if not key:
        return None
    with connect() as conn:
        stat = conn.execute(
            "SELECT lemma, lemma_key, cnt, pos_id FROM lemma_stats WHERE lemma_key = ?",
            (key,),
        ).fetchone()
        if not stat:
            return None
        rows = conn.execute(
            """
            SELECT l.entry_id, l.sense_index, l.is_primary, l.pos_id,
                   e.traditional, e.simplified, e.pinyin, e.senses_json
            FROM lemmas l
            JOIN entries e ON e.id = l.entry_id
            WHERE l.lemma_key = ?
            ORDER BY CAST(json_extract(e.senses_json, '$[0].rank') AS REAL) DESC,
                     l.is_primary DESC,
                     CASE
                       WHEN length(e.simplified) BETWEEN 2 AND 4 THEN 0
                       WHEN length(e.simplified) = 1 THEN 2
                       ELSE 1
                     END,
                     CASE WHEN e.senses_json LIKE '%"ex":[{%' THEN 0 ELSE 1 END,
                     length(e.simplified) ASC,
                     e.simplified ASC
            LIMIT 72
            """,
            (key,),
        ).fetchall()
        counts = conn.execute(
            "SELECT pos_id, COUNT(*) AS n FROM lemmas WHERE lemma_key = ? GROUP BY pos_id",
            (key,),
        ).fetchall()
        related_rows = conn.execute(
            """
            SELECT lemma, lemma_key, cnt, pos_id, preview
            FROM lemma_stats
            WHERE lemma_key > ? AND lemma_key < ?
            ORDER BY cnt DESC
            LIMIT 60
            """,
            (key, prefix_hi(key)),
        ).fetchall()

    grouped: dict[str, list[dict]] = {}
    flat_items: list[dict] = []
    seen_items: set[tuple] = set()
    for row in rows:
        try:
            senses = json.loads(row["senses_json"])
        except json.JSONDecodeError:
            continue
        index = row["sense_index"]
        if index >= len(senses):
            continue
        sense = expand_sense(senses[index])
        fingerprint = (row["simplified"], row["pinyin"], tuple(part["text"] for part in sense["parts"]))
        if fingerprint in seen_items:
            continue
        seen_items.add(fingerprint)
        item = {
            "entryId": row["entry_id"],
            "traditional": row["traditional"],
            "simplified": row["simplified"],
            "pinyin": row["pinyin"],
            "syllables": zh_syllables(row["pinyin"]),
            "domains": sense["domains"],
            "notes": sense["notes"],
            "unverified": sense["unverified"],
            "parts": sense["parts"],
            "examples": sense["examples"],
            "rank": sense.get("rank") or 0,
        }
        pos_id = row["pos_id"] or sense["pos"]["id"]
        grouped.setdefault(pos_id, []).append(item)
        flat_items.append(item)

    groups = []
    for pos_id in POS_BY_ID:
        items = grouped.get(pos_id)
        if items:
            groups.append({"pos": pos_info(pos_id), "items": items})
    groups.sort(key=lambda group: -max((item.get("rank") or 0) for item in group["items"]))

    related = []
    for row in related_rows:
        rest = row["lemma_key"][len(key) :]
        if not rest:
            continue
        short = 1 if active() in {"ja", "ko"} else 3
        if rest[0] != " " and len(rest) < short:
            continue
        if len(rest) > 28:
            continue
        related.append(
            {
                "lemma": row["lemma"],
                "key": row["lemma_key"],
                "count": row["cnt"],
                "pos": pos_info(row["pos_id"]),
                "preview": loads(row["preview"]),
            }
        )
    related.sort(key=lambda item: (item["key"].count(" "), len(item["key"]), -item["count"]))
    related = related[:10]

    reading = ""
    if active() == "ja":
        for item in flat_items:
            for part in item.get("parts") or []:
                text = part.get("text") or ""
                if re.search(r"[\u3040-\u30ff]", text) and norm_ja(text) != key:
                    reading = text
                    break
            if reading:
                break
    syllable_text = reading or syllables(active(), stat["lemma"])
    summary = [
        {"pos": pos_info(row["pos_id"]), "count": row["n"]}
        for row in sorted(counts, key=lambda item: -item["n"])
    ]
    examples = collect_examples(flat_items, stat["lemma"])
    for item in flat_items:
        item.pop("examples", None)
    return {
        "kind": "de",
        "title": stat["lemma"],
        "key": stat["lemma_key"],
        "syllables": syllable_text,
        "total": stat["cnt"],
        "shown": len(flat_items),
        "groups": groups,
        "examples": examples,
        "related": related,
        "grammar": {
            "syllables": syllable_text if "·" in syllable_text else stat["lemma"],
            "pos": summary,
            "total": stat["cnt"],
        },
    }


def load_entry_row(conn: sqlite3.Connection, entry_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT id, traditional, simplified, pinyin, senses_json FROM entries WHERE id = ?",
        (entry_id,),
    ).fetchone()


def related_chinese(conn: sqlite3.Connection, entry_id: int, senses: list[dict]) -> list[dict]:
    keys = []
    for sense in senses:
        for part in sense.get("parts") or []:
            key = part.get("key") or ""
            if key and key not in keys:
                keys.append(key)
    if not keys:
        return []
    placeholders = ",".join("?" for _ in keys)
    counts = {
        row["lemma_key"]: row["cnt"]
        for row in conn.execute(
            f"SELECT lemma_key, cnt FROM lemma_stats WHERE lemma_key IN ({placeholders})",
            keys,
        )
    }
    ranked = sorted(keys, key=lambda item: counts.get(item, 9999))
    related = []
    seen = {entry_id}
    for key in ranked:
        count = counts.get(key, 0)
        if count < 2 or count > 60:
            continue
        rows = conn.execute(
            """
            SELECT e.id, e.traditional, e.simplified, e.pinyin, e.senses_json
            FROM lemmas l
            JOIN entries e ON e.id = l.entry_id
            WHERE l.lemma_key = ? AND e.id != ?
            GROUP BY e.id
            LIMIT 3
            """,
            (key, entry_id),
        ).fetchall()
        for row in rows:
            if row["id"] in seen:
                continue
            seen.add(row["id"])
            related.append(
                {
                    "id": row["id"],
                    "traditional": row["traditional"],
                    "simplified": row["simplified"],
                    "pinyin": row["pinyin"],
                    "gloss": short_gloss(row["senses_json"]),
                }
            )
            if len(related) >= 8:
                return related
    return related


def chinese_article(entry_id: int) -> dict | None:
    with connect() as conn:
        row = load_entry_row(conn, entry_id)
        if not row:
            return None
        raw_senses = loads(row["senses_json"])
        senses = [expand_sense(sense) for sense in raw_senses]
        related = related_chinese(conn, entry_id, raw_senses)
    grouped: dict[str, list[dict]] = {}
    for sense in senses:
        if not sense["parts"]:
            continue
        grouped.setdefault(sense["pos"]["id"], []).append(
            {
                "domains": sense["domains"],
                "notes": sense["notes"],
                "unverified": sense["unverified"],
                "parts": sense["parts"],
                "examples": sense["examples"],
                "traditional": row["traditional"],
                "simplified": row["simplified"],
            }
        )
    groups = [{"pos": pos_info(pos_id), "items": grouped[pos_id]} for pos_id in POS_BY_ID if grouped.get(pos_id)]
    domains: list[str] = []
    for sense in senses:
        for domain in sense["domains"]:
            if domain not in domains:
                domains.append(domain)
    placeholder = {
        "traditional": row["traditional"],
        "simplified": row["simplified"],
        "examples": [example for sense in senses for example in sense["examples"]],
    }
    return {
        "kind": "zh",
        "id": row["id"],
        "traditional": row["traditional"],
        "simplified": row["simplified"],
        "pinyin": row["pinyin"],
        "syllables": zh_syllables(row["pinyin"]),
        "groups": groups,
        "examples": collect_examples([placeholder]),
        "related": related,
        "grammar": {
            "traditional": row["traditional"],
            "simplified": row["simplified"],
            "pinyin": row["pinyin"],
            "syllables": zh_syllables(row["pinyin"]),
            "pos": [group["pos"] for group in groups],
            "domains": domains[:6],
        },
    }


def meta() -> dict:
    lang = active()
    info = LANGS[lang]
    target = "英" if gloss() == "en" else "漢"
    gloss_name = "英文" if gloss() == "en" else "中文"
    native = info["sub"].split(" · ")[0]
    with connect() as conn:
        rows = conn.execute("SELECT key, value FROM meta").fetchall()
    data = {row["key"]: row["value"] for row in rows}
    return {
        "lang": lang,
        "gloss": gloss(),
        "name": f"{info['seal']}{target}字典",
        "foreign": info["foreign"],
        "sub": f"{native} · {gloss_name}",
        "seal": info["seal"],
        "speech": info["speech"],
        "entries": int(data.get("entries") or 0),
        "lemmas": int(data.get("lemmas") or 0),
        "examples": int(data.get("examples") or 0),
        "updated": data.get("updated") or "",
        "source": data.get("source") or "",
        "license": data.get("license") or "",
        "url": data.get("url") or "",
    }


def static_file(url_path: str) -> Path | None:
    rel = unquote(url_path).lstrip("/") or "index.html"
    if rel.endswith("/"):
        rel += "index.html"
    root = PUBLIC.resolve()
    path = (PUBLIC / rel).resolve()
    try:
        path.relative_to(root)
    except ValueError:
        return None
    return path if path.is_file() else None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:
        if args and str(args[0]).startswith("GET /api"):
            sys.stderr.write("%s\n" % (fmt % args))

    def session_token(self) -> str:
        for part in self.headers.get("Cookie", "").split(";"):
            name, _, value = part.strip().partition("=")
            if name == "dict_session":
                return value
        return ""

    def send_json(self, payload: dict, status: int = 200, session: str | None = None, clear_session: bool = False) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if clear_session:
            self.send_header("Set-Cookie", "dict_session=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0")
        elif session:
            self.send_header("Set-Cookie", f"dict_session={session}; HttpOnly; SameSite=Lax; Path=/; Max-Age=2592000")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length < 0 or length > 4096:
            raise ValueError("bad-json")
        raw = self.rfile.read(length) if length else b"{}"
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("bad-json")
        return data

    def send_file(self, path: Path) -> None:
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", TYPES.get(path.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        lang = params.get("lang", ["de"])[0]
        if lang not in LANGS:
            lang = "de"
        token = _LANG.set(lang)
        gloss_token = _GLOSS.set("en" if params.get("gloss", ["zh"])[0] == "en" else "zh")
        try:
            if parsed.path == "/api/languages":
                self.send_json({"languages": [{"id": code, **{key: LANGS[code][key] for key in ("name", "foreign", "sub", "seal", "speech")}} for code in ORDER]})
                return
            if parsed.path == "/api/account":
                self.send_json(account_for_token(self.session_token()))
                return
            if parsed.path.startswith("/api/") and not allows(lang, self.session_token()):
                self.send_json({"error": "locked"}, 402)
                return
            if parsed.path.startswith("/api/"):
                ensure_db(lang)
            if parsed.path == "/api/meta":
                self.send_json(meta())
                return
            if parsed.path == "/api/search":
                self.send_json(search(params.get("q", [""])[0]))
                return
            if parsed.path == "/api/lemma":
                article = lemma_article(params.get("q", [""])[0])
                if not article:
                    self.send_json({"error": "not found"}, 404)
                    return
                self.send_json(article)
                return
            if parsed.path == "/api/images":
                self.send_json({"query": params.get("q", [""])[0], "images": images_for(params.get("q", [""])[0])})
                return
            if parsed.path == "/api/examples":
                query = params.get("q", [""])[0]
                side = params.get("side", [""])[0]
                self.send_json({"query": query, "examples": examples_for(query, lang, side, gloss()), "source": "Tatoeba", "license": "CC BY 2.0 FR"})
                return
            if parsed.path == "/api/web":
                self.send_json(explain(params.get("q", [""])[0], lang))
                return
            if parsed.path == "/api/entry":
                try:
                    entry_id = int(params.get("id", ["0"])[0])
                except ValueError:
                    self.send_json({"error": "bad id"}, 400)
                    return
                article = chinese_article(entry_id)
                if not article:
                    self.send_json({"error": "not found"}, 404)
                    return
                self.send_json(article)
                return
        except (sqlite3.Error, OSError, ValueError) as exc:
            self.send_json({"error": str(exc)}, 500)
            return
        finally:
            _LANG.reset(token)
            _GLOSS.reset(gloss_token)

        path = static_file(parsed.path)
        if path is None:
            self.send_json({"error": "not found"}, 404)
            return
        self.send_file(path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            data = self.read_json()
            if parsed.path == "/api/register":
                account, token = register(data.get("email", ""), data.get("password", ""))
                self.send_json(account, session=token)
                return
            if parsed.path == "/api/login":
                account, token = login(data.get("email", ""), data.get("password", ""))
                self.send_json(account, session=token)
                return
            if parsed.path == "/api/logout":
                logout(self.session_token())
                self.send_json({"email": "", "unlocked": False}, clear_session=True)
                return
            if parsed.path == "/api/purchase":
                self.send_json(purchase(self.session_token()))
                return
            self.send_json({"error": "not found"}, 404)
        except ValueError as exc:
            code = str(exc)
            status = 401 if code in {"bad-login", "unauthorized"} else 400
            self.send_json({"error": code}, status)
        except (sqlite3.Error, json.JSONDecodeError, OSError):
            self.send_json({"error": "bad-json"}, 400)


def main() -> None:
    init_db()
    ensure_db()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"字典  http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
        server.server_close()


if __name__ == "__main__":
    main()
