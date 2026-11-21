"""Shared text helpers for the German–Chinese dictionary."""

from __future__ import annotations

import re

SCHEMA = "1"

# id, Traditional Chinese label, English label, HanDeDict tags
CATALOG = [
    ("noun", "名詞", "Noun", ["S"]),
    ("verb", "動詞", "Verb", ["V"]),
    ("adj", "形容詞", "Adjective", ["Adj"]),
    ("adv", "副詞", "Adverb", ["Adv"]),
    ("prep", "介詞", "Preposition", ["P"]),
    ("conj", "連詞", "Conjunction", ["Konj"]),
    ("pron", "代詞", "Pronoun", ["Pron"]),
    ("num", "數詞", "Numeral", ["Num"]),
    ("mw", "量詞", "Measure", ["Zähl"]),
    ("intj", "感嘆詞", "Interjection", ["Int"]),
    ("phrase", "短語", "Phrase", ["Phrase"]),
    ("idiom", "慣用語", "Idiom", ["Redew"]),
    ("prov", "諺語", "Proverb", ["Sprichw"]),
    ("name", "專名", "Name", ["Eig"]),
    ("place", "地名", "Place", ["Geo"]),
    ("org", "機構", "Organization", ["Org"]),
    ("prefix", "前綴", "Prefix", ["Vorsilbe"]),
    ("q", "問句", "Question", ["Frage"]),
    ("clause", "句子", "Clause", ["Satz"]),
    ("gram", "文法", "Grammar", ["Grammatik"]),
    ("other", "其他", "Other", ["X"]),
]

POS_ORDER = [item[0] for item in CATALOG] + ["none"]
POS_BY_ID = {
    item[0]: {"id": item[0], "zh": item[1], "en": item[2]} for item in CATALOG
}
POS_BY_ID["none"] = {"id": "none", "zh": "其他釋義", "en": "Sense"}
TAG_TO_POS = {}
for item in CATALOG:
    for tag in item[3]:
        TAG_TO_POS[tag] = item[0]

DOMAINS = {
    "Med": "醫學",
    "Chem": "化學",
    "Math": "數學",
    "Phys": "物理",
    "Bio": "生物",
    "Bot": "植物",
    "Zool": "動物",
    "Tech": "科技",
    "EDV": "資訊",
    "Wirtsch": "經濟",
    "Pol": "政治",
    "Rechtsw": "法律",
    "Gesch": "歷史",
    "Mil": "軍事",
    "Sprachw": "語言學",
    "Sport": "體育",
    "Mus": "音樂",
    "Arch": "建築",
    "Anat": "解剖",
    "Geo": "地理",
    "Geol": "地質",
    "Rel": "宗教",
    "Psych": "心理",
    "Edu": "教育",
    "Ess": "飲食",
    "Lit": "文學",
    "Kunst": "藝術",
    "Astron": "天文",
    "Astrol": "占星",
    "Philos": "哲學",
    "Agrar": "農業",
    "Pharm": "藥學",
    "Met": "氣象",
    "Naut": "航海",
    "Myth": "神話",
    "Buddh": "佛教",
    "TCM": "中醫",
    "umg": "口語",
    "vulg": "粗俗",
    "alt": "舊稱",
    "hist.": "史語",
    "temp": "時間",
    "Fam": "姓氏",
    "Pers": "人名",
    "Vorn": "名字",
    "Film": "電影",
    "Tw": "台灣",
    "lit.": "書面",
    "kanton.": "粵語",
    "Druckw": "印刷",
    "Soz": "社會",
    "Ethn": "民族",
    "Publ": "出版",
    "Infra": "建設",
    "Kfz": "車輛",
    "Ecol": "生態",
    "Ökol": "生態",
    "jap.": "日語",
}

FLAGS = {"u.E.", "u.E"}
KNOWN_TAGS = set(TAG_TO_POS) | set(DOMAINS) | FLAGS

ARTICLES = {
    "der", "die", "das", "ein", "eine", "einen", "einem", "einer", "eines",
    "den", "dem", "des", "im", "am", "zum", "zur", "vom", "beim", "ins", "ans",
}

STOPWORDS = ARTICLES | {
    "und", "oder", "aber", "denn", "sondern", "als", "wie", "dass", "daß",
    "zu", "in", "an", "auf", "mit", "von", "nach", "vor", "bei", "aus", "für",
    "uber", "ueber", "unter", "zwischen", "ohne", "um", "durch", "gegen",
    "ist", "sind", "war", "sein", "hat", "haben", "wird", "werden", "kann",
    "nicht", "auch", "sich", "es", "er", "sie", "wir", "ich", "du", "man",
    "so", "da", "wenn", "noch", "schon", "nur", "sehr", "mehr", "kein",
    "keine", "keinem", "keinen", "einer", "etwas", "nichts", "hier", "dort",
    "etc", "usw", "bzw", "ca", "zb", "dh", "ua",
}

_TONE_CHARS = {
    "a": "āáǎàa",
    "e": "ēéěèe",
    "i": "īíǐìi",
    "o": "ōóǒòo",
    "u": "ūúǔùu",
    "ü": "ǖǘǚǜü",
    "A": "ĀÁǍÀA",
    "E": "ĒÉĚÈE",
    "I": "ĪÍǏÌI",
    "O": "ŌÓǑÒO",
    "U": "ŪÚǓÙU",
    "Ü": "ǕǗǙǛÜ",
}

def _tone_table() -> dict[int, str]:
    pairs = {
        "a": "āáǎà",
        "e": "ēéěè",
        "i": "īíǐì",
        "o": "ōóǒò",
        "u": "ūúǔùǖǘǚǜüÜ",
        "n": "ńňǹ",
    }
    table: dict[int, str] = {}
    for plain, marked in pairs.items():
        for char in marked:
            table[ord(char)] = plain
    return table


_TONE_STRIP = _tone_table()

try:
    import pyphen

    _HYPHEN = pyphen.Pyphen(lang="de_DE")
except Exception:
    _HYPHEN = None


def prefix_hi(value: str) -> str:
    if not value:
        return value
    return value[:-1] + chr(ord(value[-1]) + 1)


def norm_de(value: str) -> str:
    text = value.strip().lower().replace("ß", "ss")
    text = text.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    text = re.sub(r"[^a-z0-9\s]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def norm_py(value: str) -> str:
    text = value.strip().lower().replace("u:", "u")
    text = text.translate(_TONE_STRIP).replace("v", "u")
    return re.sub(r"[^a-z]", "", text)


def apply_tone(body: str, tone: int) -> str:
    body = body.replace("u:", "ü").replace("U:", "Ü").replace("v", "ü").replace("V", "Ü")
    if tone in (0, 5):
        return body
    lower = body.lower()
    index = -1
    for vowel in ("a", "e"):
        found = lower.find(vowel)
        if found >= 0:
            index = found
            break
    if index < 0:
        ou = lower.find("ou")
        if ou >= 0:
            index = ou
        else:
            for i, char in enumerate(lower):
                if char in "aeiouü":
                    index = i
    if index < 0 or not 1 <= tone <= 5:
        return body
    accented = _TONE_CHARS.get(body[index])
    if not accented:
        return body
    return body[:index] + accented[tone - 1] + body[index + 1 :]


def convert_pinyin(raw: str) -> tuple[str, str]:
    marked: list[str] = []
    plain: list[str] = []
    for syllable in raw.strip().split():
        match = re.fullmatch(r"([A-Za-züÜvV:]+)(\d)?", syllable)
        if not match:
            marked.append(syllable)
            plain.append(norm_py(syllable))
            continue
        tone = int(match.group(2)) if match.group(2) else 5
        nice = apply_tone(match.group(1), tone)
        marked.append(nice)
        plain.append(norm_py(nice))
    return " ".join(marked), "".join(plain)


def zh_syllables(pinyin: str) -> str:
    parts = [part for part in pinyin.split() if part]
    return " · ".join(parts)


PINYIN_SYLLABLES = frozenset(
    """
    a ai an ang ao ba bai ban bang bao bei ben beng bi bian biao bie bin bing bo bu
    ca cai can cang cao ce cen ceng cha chai chan chang chao che chen cheng chi chong chou chu
    chua chuai chuan chuang chui chun chuo ci cong cou cu cuan cui cun cuo
    da dai dan dang dao de dei den deng di dia dian diao die ding diu dong dou du duan dui dun duo
    e ei en eng er fa fan fang fei fen feng fo fou fu
    ga gai gan gang gao ge gei gen geng gong gou gu gua guai guan guang gui gun guo
    ha hai han hang hao he hei hen heng hong hou hu hua huai huan huang hui hun huo
    ji jia jian jiang jiao jie jin jing jiong jiu ju juan jue jun
    ka kai kan kang kao ke kei ken keng kong kou ku kua kuai kuan kuang kui kun kuo
    la lai lan lang lao le lei leng li lia lian liang liao lie lin ling liu lo long lou lu luan lue lun luo
    ma mai man mang mao me mei men meng mi mian miao mie min ming miu mo mou mu
    na nai nan nang nao ne nei nen neng ni nian niang niao nie nin ning niu nong nou nu nuan nue nuo
    o ou pa pai pan pang pao pei pen peng pi pian piao pie pin ping po pou pu
    qi qia qian qiang qiao qie qin qing qiong qiu qu quan que qun
    ran rang rao re ren reng ri rong rou ru rua ruan rui run ruo
    sa sai san sang sao se sen seng sha shai shan shang shao she shei shen sheng shi shou shu shua
    shuai shuan shuang shui shun shuo si song sou su suan sui sun suo
    ta tai tan tang tao te teng ti tian tiao tie ting tong tou tu tuan tui tun tuo
    wa wai wan wang wei wen weng wo wu
    xi xia xian xiang xiao xie xin xing xiong xiu xu xuan xue xun
    ya yan yang yao ye yi yin ying yo yong you yu yuan yue yun
    za zai zan zang zao ze zei zen zeng zha zhai zhan zhang zhao zhe zhei zhen zheng zhi zhong zhou
    zhu zhua zhuai zhuan zhuang zhui zhun zhuo zi zong zou zu zuan zui zun zuo
    """.split()
)


def is_pinyin(value: str) -> bool:
    text = norm_py(value)
    if len(text) < 2:
        return False
    index = 0
    while index < len(text):
        matched = False
        for size in (6, 5, 4, 3, 2, 1):
            if text[index : index + size] in PINYIN_SYLLABLES:
                index += size
                matched = True
                break
        if not matched:
            return False
    return True


def german_syllables(text: str) -> str:
    return _syllabify(text, _HYPHEN, r"[A-Za-zÄÖÜäöüß]+")


_HYPHENS: dict[str, object] = {}


def syllables(lang: str, text: str) -> str:
    if lang == "de":
        return german_syllables(text)
    code = {"fr": "fr", "es": "es"}.get(lang)
    if not text or not code:
        return text
    if code not in _HYPHENS:
        try:
            import pyphen

            _HYPHENS[code] = pyphen.Pyphen(lang=code)
        except Exception:
            _HYPHENS[code] = None
    return _syllabify(text, _HYPHENS[code], r"[A-Za-zÀ-ÖØ-öø-ÿ]+")


def _syllabify(text: str, hyphenator, pattern: str) -> str:
    if not text or hyphenator is None:
        return text

    def split(match: re.Match[str]) -> str:
        word = match.group(0)
        if len(word) < 5:
            return word
        return hyphenator.inserted(word, hyphen="·")

    return re.sub(pattern, split, text)
