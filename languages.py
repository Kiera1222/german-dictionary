"""Language profiles for the desktop dictionaries."""

from __future__ import annotations

import re
import unicodedata

from dictlib import norm_de

LANGS = {
    "de": {
        "id": "de",
        "name": "德漢字典",
        "foreign": "德文",
        "sub": "Deutsch · 中文",
        "seal": "德",
        "speech": "de-DE",
        "html": "de",
        "latin": True,
    },
    "fr": {
        "id": "fr",
        "name": "法漢字典",
        "foreign": "法文",
        "sub": "Français · 中文",
        "seal": "法",
        "speech": "fr-FR",
        "html": "fr",
        "latin": True,
    },
    "es": {
        "id": "es",
        "name": "西漢字典",
        "foreign": "西班牙文",
        "sub": "Español · 中文",
        "seal": "西",
        "speech": "es-ES",
        "html": "es",
        "latin": True,
    },
    "it": {
        "id": "it",
        "name": "意漢字典",
        "foreign": "義大利文",
        "sub": "Italiano · 中文",
        "seal": "意",
        "speech": "it-IT",
        "html": "it",
        "latin": True,
    },
    "pt": {
        "id": "pt",
        "name": "葡漢字典",
        "foreign": "葡萄牙文",
        "sub": "Português · 中文",
        "seal": "葡",
        "speech": "pt-PT",
        "html": "pt",
        "latin": True,
    },
    "ru": {
        "id": "ru",
        "name": "俄漢字典",
        "foreign": "俄文",
        "sub": "Русский · 中文",
        "seal": "俄",
        "speech": "ru-RU",
        "html": "ru",
        "latin": False,
    },
    "ar": {
        "id": "ar",
        "name": "阿漢字典",
        "foreign": "阿拉伯文",
        "sub": "العربية · 中文",
        "seal": "阿",
        "speech": "ar-SA",
        "html": "ar",
        "latin": False,
    },
    "la": {
        "id": "la",
        "name": "拉漢字典",
        "foreign": "拉丁文",
        "sub": "Latina · 中文",
        "seal": "拉",
        "speech": "la",
        "html": "la",
        "latin": True,
    },
    "ko": {
        "id": "ko",
        "name": "韓漢字典",
        "foreign": "韓文",
        "sub": "한국어 · 中文",
        "seal": "韓",
        "speech": "ko-KR",
        "html": "ko",
        "latin": False,
    },
    "ja": {
        "id": "ja",
        "name": "日漢字典",
        "foreign": "日文",
        "sub": "日本語 · 中文",
        "seal": "日",
        "speech": "ja-JP",
        "html": "ja",
        "latin": False,
    },
}

ORDER = ["de", "fr", "es", "it", "pt", "ru", "ar", "la", "ko", "ja"]

FR_ARTICLES = {"le", "la", "les", "un", "une", "des", "du", "au", "aux", "l", "d", "de"}
ES_ARTICLES = {"el", "la", "los", "las", "un", "una", "unos", "unas", "del", "al", "lo"}
IT_ARTICLES = {"il", "lo", "la", "i", "gli", "le", "un", "uno", "una", "del", "dello", "della", "dei", "degli", "delle", "al", "allo", "alla", "ai", "agli", "alle", "l", "d"}
PT_ARTICLES = {"o", "a", "os", "as", "um", "uma", "uns", "umas", "do", "da", "dos", "das", "ao", "aos", "no", "na", "nos", "nas"}
FR_STOP = FR_ARTICLES | {"et", "ou", "mais", "donc", "car", "ni", "que", "qui", "dans", "sur", "par", "pour", "avec", "sans", "est", "sont", "une", "ce", "se", "ne", "pas", "plus", "en", "y", "a"}
ES_STOP = ES_ARTICLES | {"y", "o", "u", "pero", "porque", "que", "de", "en", "con", "por", "para", "sin", "es", "son", "no", "un", "una", "se", "su", "sus", "lo", "como"}
IT_STOP = IT_ARTICLES | {"e", "ed", "o", "ma", "che", "di", "a", "da", "in", "con", "su", "per", "tra", "fra", "non", "si", "il", "lo", "la", "un", "come", "piu"}
PT_STOP = PT_ARTICLES | {"e", "ou", "mas", "que", "de", "em", "com", "por", "para", "sem", "nao", "se", "um", "uma", "como", "os", "as"}
LA_STOP = {"et", "est", "non", "in", "ad", "cum", "sed", "ut", "qui", "quod", "que", "si", "aut", "nec", "ex", "ab", "per", "de"}
RU_STOP = {"и", "в", "на", "не", "что", "это", "как", "но", "по", "из", "за", "от", "для", "или", "же", "бы", "то", "он", "она", "они", "его", "ее"}
AR_STOP = {"في", "من", "على", "الى", "هذا", "هذه", "كان", "لا", "ما", "عن", "ان", "هو", "هي"}
KO_STOP = {"또는", "및", "등", "그리고", "그", "이", "가", "을", "를", "은", "는", "의", "에", "에서", "와", "과", "도", "로", "으로", "하다", "있다", "없다", "위한", "대한", "때", "수", "것"}

_DIGRAPH = {
    "きゃ": "kya", "きゅ": "kyu", "きょ": "kyo",
    "しゃ": "sha", "しゅ": "shu", "しょ": "sho",
    "ちゃ": "cha", "ちゅ": "chu", "ちょ": "cho",
    "にゃ": "nya", "にゅ": "nyu", "にょ": "nyo",
    "ひゃ": "hya", "ひゅ": "hyu", "ひょ": "hyo",
    "みゃ": "mya", "みゅ": "myu", "みょ": "myo",
    "りゃ": "rya", "りゅ": "ryu", "りょ": "ryo",
    "ぎゃ": "gya", "ぎゅ": "gyu", "ぎょ": "gyo",
    "じゃ": "ja", "じゅ": "ju", "じょ": "jo",
    "びゃ": "bya", "びゅ": "byu", "びょ": "byo",
    "ぴゃ": "pya", "ぴゅ": "pyu", "ぴょ": "pyo",
}
_MORA = {
    "あ": "a", "い": "i", "う": "u", "え": "e", "お": "o",
    "か": "ka", "き": "ki", "く": "ku", "け": "ke", "こ": "ko",
    "さ": "sa", "し": "shi", "す": "su", "せ": "se", "そ": "so",
    "た": "ta", "ち": "chi", "つ": "tsu", "て": "te", "と": "to",
    "な": "na", "に": "ni", "ぬ": "nu", "ね": "ne", "の": "no",
    "は": "ha", "ひ": "hi", "ふ": "fu", "へ": "he", "ほ": "ho",
    "ま": "ma", "み": "mi", "む": "mu", "め": "me", "も": "mo",
    "や": "ya", "ゆ": "yu", "よ": "yo",
    "ら": "ra", "り": "ri", "る": "ru", "れ": "re", "ろ": "ro",
    "わ": "wa", "を": "o", "ん": "n",
    "が": "ga", "ぎ": "gi", "ぐ": "gu", "げ": "ge", "ご": "go",
    "ざ": "za", "じ": "ji", "ず": "zu", "ぜ": "ze", "ぞ": "zo",
    "だ": "da", "ぢ": "ji", "づ": "zu", "で": "de", "ど": "do",
    "ば": "ba", "び": "bi", "ぶ": "bu", "べ": "be", "ぼ": "bo",
    "ぱ": "pa", "ぴ": "pi", "ぷ": "pu", "ぺ": "pe", "ぽ": "po",
    "ぁ": "a", "ぃ": "i", "ぅ": "u", "ぇ": "e", "ぉ": "o",
}


def fold_latin(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.strip().lower())
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.replace("ß", "ss").replace("œ", "oe").replace("æ", "ae")
    text = re.sub(r"[^a-z0-9\s]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def norm_ko(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).lower()
    text = re.sub(r"[^0-9\uac00-\ud7af]", "", text)
    return text.strip()


def norm_ja(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).lower()
    chars = []
    for char in text:
        code = ord(char)
        if 0x30A1 <= code <= 0x30F6:
            chars.append(chr(code - 0x60))
        else:
            chars.append(char)
    text = "".join(chars)
    text = text.replace("ゔ", "う")
    return re.sub(r"[^0-9a-z\u3040-\u309f\u4e00-\u9fff]", "", text)


def norm_ru(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).casefold().replace("ё", "е")
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"[^0-9\u0400-\u04ff\s]", "", text)
    return re.sub(r"\s+", " ", text).strip()


_ARABIC_MARKS = dict.fromkeys(map(ord, "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0653\u0654\u0655\u0656\u0657\u0658\u0670\u0640"), None)
_ARABIC_FOLDS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه"})


def norm_ar(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).translate(_ARABIC_MARKS).translate(_ARABIC_FOLDS)
    text = re.sub(r"[^\u0621-\u064a0-9\s]", "", text)
    words = []
    for word in re.sub(r"\s+", " ", text).strip().split():
        if word.startswith("ال") and len(word) > 3:
            word = word[2:]
        if word:
            words.append(word)
    return " ".join(words)


def norm_foreign(lang: str, value: str) -> str:
    if lang == "ko":
        return norm_ko(value)
    if lang == "ja":
        return norm_ja(value)
    if lang == "de":
        return norm_de(value)
    if lang == "ru":
        return norm_ru(value)
    if lang == "ar":
        return norm_ar(value)
    return fold_latin(value)


def kana_to_romaji(reading: str) -> str:
    text = norm_ja(reading)
    if not text or not re.search(r"[\u3040-\u309f]", text):
        return ""
    out = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "ー":
            if out and out[-1][-1] in "aiueo":
                out.append(out[-1][-1])
            index += 1
            continue
        if char == "っ":
            pair = text[index + 1 : index + 3]
            mora = _DIGRAPH.get(pair) or _MORA.get(text[index + 1 : index + 2], "")
            if mora:
                out.append(mora[0])
            index += 1
            continue
        pair = text[index : index + 2]
        if pair in _DIGRAPH:
            out.append(_DIGRAPH[pair])
            index += 2
            continue
        mora = _MORA.get(char)
        if mora:
            out.append(mora)
            index += 1
            continue
        if char.isascii():
            out.append(char)
        index += 1
    return "".join(out)
