import Foundation

struct Language: Identifiable, Hashable {
    let id: String
    let name: String
    let foreign: String
    let englishName: String
    let code: String
    let sub: String
    let seal: String
    let speech: String

    static let all: [Language] = [
        Language(id: "de", name: "德漢字典", foreign: "德文", englishName: "German", code: "De", sub: "Deutsch · 中文", seal: "德", speech: "de-DE"),
        Language(id: "fr", name: "法漢字典", foreign: "法文", englishName: "French", code: "Fr", sub: "Français · 中文", seal: "法", speech: "fr-FR"),
        Language(id: "es", name: "西漢字典", foreign: "西班牙文", englishName: "Spanish", code: "Es", sub: "Español · 中文", seal: "西", speech: "es-ES"),
        Language(id: "it", name: "意漢字典", foreign: "義大利文", englishName: "Italian", code: "It", sub: "Italiano · 中文", seal: "意", speech: "it-IT"),
        Language(id: "pt", name: "葡漢字典", foreign: "葡萄牙文", englishName: "Portuguese", code: "Pt", sub: "Português · 中文", seal: "葡", speech: "pt-PT"),
        Language(id: "ru", name: "俄漢字典", foreign: "俄文", englishName: "Russian", code: "Ru", sub: "Русский · 中文", seal: "俄", speech: "ru-RU"),
        Language(id: "ar", name: "阿漢字典", foreign: "阿拉伯文", englishName: "Arabic", code: "Ar", sub: "العربية · 中文", seal: "阿", speech: "ar-SA"),
        Language(id: "la", name: "拉漢字典", foreign: "拉丁文", englishName: "Latin", code: "La", sub: "Latina · 中文", seal: "拉", speech: "la"),
        Language(id: "ko", name: "韓漢字典", foreign: "韓文", englishName: "Korean", code: "Ko", sub: "한국어 · 中文", seal: "韓", speech: "ko-KR"),
        Language(id: "ja", name: "日漢字典", foreign: "日文", englishName: "Japanese", code: "Ja", sub: "日本語 · 中文", seal: "日", speech: "ja-JP"),
    ]

    static let freeIDs: Set<String> = ["de", "fr", "es", "ko", "ja"]

    static func find(_ id: String) -> Language {
        all.first { $0.id == id } ?? all[0]
    }

    static func isFree(_ id: String) -> Bool {
        freeIDs.contains(id)
    }

    var databaseName: String {
        id == "de" ? "dictionary.sqlite" : "\(id).sqlite"
    }
}

enum PartOfSpeech {
    static let order = [
        "noun", "verb", "adj", "adv", "prep", "conj", "pron", "num", "mw", "intj",
        "phrase", "idiom", "prov", "name", "place", "org", "prefix", "q", "clause", "gram", "other", "none",
    ]
    static let labels: [String: String] = [
        "noun": "名詞", "verb": "動詞", "adj": "形容詞", "adv": "副詞", "prep": "介詞",
        "conj": "連詞", "pron": "代詞", "num": "數詞", "mw": "量詞", "intj": "感嘆詞",
        "phrase": "短語", "idiom": "慣用語", "prov": "諺語", "name": "專名", "place": "地名",
        "org": "機構", "prefix": "前綴", "q": "問句", "clause": "句子", "gram": "文法",
        "other": "其他", "none": "其他釋義",
    ]
    static let englishLabels: [String: String] = [
        "noun": "Noun", "verb": "Verb", "adj": "Adjective", "adv": "Adverb", "prep": "Preposition",
        "conj": "Conjunction", "pron": "Pronoun", "num": "Numeral", "mw": "Measure", "intj": "Interjection",
        "phrase": "Phrase", "idiom": "Idiom", "prov": "Proverb", "name": "Name", "place": "Place",
        "org": "Organization", "prefix": "Prefix", "q": "Question", "clause": "Clause", "gram": "Grammar",
        "other": "Other", "none": "Sense",
    ]
    static func label(_ id: String, english: Bool = false) -> String {
        if english { return englishLabels[id] ?? "Sense" }
        return labels[id] ?? labels["none"]!
    }
}

enum TextNorm {
    static func prefixHi(_ value: String) -> String {
        guard let last = value.unicodeScalars.last else { return value }
        return String(value.dropLast()) + String(UnicodeScalar(last.value + 1)!)
    }

    static func normDe(_ value: String) -> String {
        var text = value.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        text = text.replacingOccurrences(of: "ß", with: "ss")
        text = text.replacingOccurrences(of: "ä", with: "ae")
            .replacingOccurrences(of: "ö", with: "oe")
            .replacingOccurrences(of: "ü", with: "ue")
        text = text.unicodeScalars.filter { scalar in
            let value = scalar.value
            return (value >= 97 && value <= 122) || (value >= 48 && value <= 57) || scalar == " "
        }.map(String.init).joined()
        return collapseSpaces(text)
    }

    static func foldLatin(_ value: String) -> String {
        let folded = (value.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() as NSString)
            .decomposedStringWithCompatibilityMapping
        let stripped = folded.unicodeScalars.filter { !CharacterSet.nonBaseCharacters.contains($0) }
        var text = String(String.UnicodeScalarView(stripped))
        text = text.replacingOccurrences(of: "ß", with: "ss")
            .replacingOccurrences(of: "œ", with: "oe")
            .replacingOccurrences(of: "æ", with: "ae")
        text = text.unicodeScalars.filter { scalar in
            let value = scalar.value
            return (value >= 97 && value <= 122) || (value >= 48 && value <= 57) || scalar == " "
        }.map(String.init).joined()
        return collapseSpaces(text)
    }

    static func normKo(_ value: String) -> String {
        let text = (value as NSString).precomposedStringWithCompatibilityMapping.lowercased()
        return text.unicodeScalars.filter { (0xAC00...0xD7AF).contains($0.value) || (48...57).contains($0.value) }
            .map(String.init).joined()
    }

    static func normJa(_ value: String) -> String {
        let text = (value as NSString).precomposedStringWithCompatibilityMapping.lowercased()
        var chars: [Character] = []
        for scalar in text.unicodeScalars {
            if (0x30A1...0x30F6).contains(scalar.value), let hiragana = UnicodeScalar(scalar.value - 0x60) {
                chars.append(Character(hiragana))
            } else {
                chars.append(Character(scalar))
            }
        }
        var folded = String(chars).replacingOccurrences(of: "ゔ", with: "う")
        folded = folded.unicodeScalars.filter { scalar in
            let value = scalar.value
            return (48...57).contains(value) || (97...122).contains(value)
                || (0x3040...0x309F).contains(value) || (0x4E00...0x9FFF).contains(value)
        }.map(String.init).joined()
        return folded
    }

    static func normRu(_ value: String) -> String {
        var text = (value as NSString).precomposedStringWithCompatibilityMapping.lowercased()
        text = text.replacingOccurrences(of: "ё", with: "е")
        let stripped = text.decomposedStringWithCanonicalMapping.unicodeScalars.filter {
            !CharacterSet.nonBaseCharacters.contains($0)
        }
        return collapseSpaces(String(String.UnicodeScalarView(stripped)).unicodeScalars.filter { scalar in
            (0x0400...0x04FF).contains(scalar.value) || (48...57).contains(scalar.value) || scalar == " "
        }.map(String.init).joined())
    }

    static func normAr(_ value: String) -> String {
        let marks = CharacterSet(charactersIn: "\u{064B}\u{064C}\u{064D}\u{064E}\u{064F}\u{0650}\u{0651}\u{0652}\u{0653}\u{0654}\u{0655}\u{0670}\u{0640}")
        let folded = (value as NSString).precomposedStringWithCompatibilityMapping
        let stripped = folded.unicodeScalars.filter { !marks.contains($0) }.map(String.init).joined()
        let mapped = stripped
            .replacingOccurrences(of: "أ", with: "ا")
            .replacingOccurrences(of: "إ", with: "ا")
            .replacingOccurrences(of: "آ", with: "ا")
            .replacingOccurrences(of: "ٱ", with: "ا")
            .replacingOccurrences(of: "ى", with: "ي")
            .replacingOccurrences(of: "ة", with: "ه")
        let letters = mapped.unicodeScalars.filter { scalar in
            (0x0621...0x064A).contains(scalar.value) || (48...57).contains(scalar.value) || scalar == " "
        }.map(String.init).joined()
        let words = collapseSpaces(letters).split(separator: " ").map { word -> String in
            if word.hasPrefix("ال"), word.count > 3 { return String(word.dropFirst(2)) }
            return String(word)
        }
        return words.joined(separator: " ")
    }

    static func normForeign(_ lang: String, _ value: String) -> String {
        switch lang {
        case "ko": return normKo(value)
        case "ja": return normJa(value)
        case "de": return normDe(value)
        case "ru": return normRu(value)
        case "ar": return normAr(value)
        default: return foldLatin(value)
        }
    }

    static func hasCyrillic(_ text: String) -> Bool {
        text.unicodeScalars.contains { (0x0400...0x04FF).contains($0.value) }
    }

    static func hasArabic(_ text: String) -> Bool {
        text.unicodeScalars.contains { (0x0600...0x06FF).contains($0.value) }
    }

    static func hasHan(_ text: String) -> Bool {
        text.unicodeScalars.contains { (0x3400...0x9FFF).contains($0.value) }
    }

    static func hasHangul(_ text: String) -> Bool {
        text.unicodeScalars.contains { (0xAC00...0xD7AF).contains($0.value) }
    }

    static func hasKana(_ text: String) -> Bool {
        text.unicodeScalars.contains { (0x3040...0x30FF).contains($0.value) }
    }

    static func hanOnly(_ text: String) -> String {
        text.unicodeScalars.filter { (0x3400...0x9FFF).contains($0.value) }.map(String.init).joined()
    }

    static func normPinyin(_ value: String) -> String {
        let tones: [Character: Character] = [
            "ā": "a", "á": "a", "ǎ": "a", "à": "a",
            "ē": "e", "é": "e", "ě": "e", "è": "e",
            "ī": "i", "í": "i", "ǐ": "i", "ì": "i",
            "ō": "o", "ó": "o", "ǒ": "o", "ò": "o",
            "ū": "u", "ú": "u", "ǔ": "u", "ù": "u",
            "ǖ": "u", "ǘ": "u", "ǚ": "u", "ǜ": "u", "ü": "u", "Ü": "u",
            "ń": "n", "ň": "n", "ǹ": "n",
        ]
        var text = value.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
            .replacingOccurrences(of: "u:", with: "u")
            .replacingOccurrences(of: "v", with: "u")
        text = String(text.map { tones[$0] ?? $0 })
        return text.unicodeScalars.filter { (97...122).contains($0.value) }.map(String.init).joined()
    }

    static func isPinyin(_ value: String) -> Bool {
        let text = normPinyin(value)
        guard text.count >= 2 else { return false }
        let syllables = pinyinSyllables
        var index = text.startIndex
        while index < text.endIndex {
            var matched = false
            for size in [6, 5, 4, 3, 2, 1] {
                guard let end = text.index(index, offsetBy: size, limitedBy: text.endIndex) else { continue }
                if syllables.contains(String(text[index..<end])) {
                    index = end
                    matched = true
                    break
                }
            }
            if !matched { return false }
        }
        return true
    }

    static func pinyinSyllablesText(_ pinyin: String) -> String {
        pinyin.split(separator: " ").map(String.init).filter { !$0.isEmpty }.joined(separator: " · ")
    }

    private static func collapseSpaces(_ text: String) -> String {
        text.split(whereSeparator: \.isWhitespace).joined(separator: " ")
    }

    private static let pinyinSyllables: Set<String> = Set("""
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
    """.split(whereSeparator: \.isWhitespace).map(String.init))
}
