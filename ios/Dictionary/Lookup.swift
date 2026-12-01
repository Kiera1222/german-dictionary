import Foundation

struct Photo: Identifiable, Hashable {
    let id: String
    let thumb: URL
    let full: URL
    let page: URL?
    let title: String
    let source: String
}

struct WebExplanation: Identifiable, Hashable {
    let id: String
    let source: String
    let title: String
    let extract: String
    let url: URL?
}

enum WebLookup {
    static func images(for query: String) async -> [Photo] {
        let text = clean(query)
        guard text.count >= 2 else { return [] }
        guard let url = URL(string: "https://commons.wikimedia.org/w/api.php?" + form([
            "action": "query", "format": "json", "generator": "search", "gsrsearch": text,
            "gsrnamespace": "6", "gsrlimit": "12", "prop": "imageinfo", "iiprop": "url|mime", "iiurlwidth": "640",
        ])) else { return [] }
        guard let json = await fetchJSON(url),
              let pages = (json["query"] as? [String: Any])?["pages"] as? [String: Any] else { return [] }
        let allowed = Set(["image/jpeg", "image/png", "image/webp", "image/gif"])
        let ordered = pages.values.compactMap { $0 as? [String: Any] }.sorted {
            ($0["index"] as? Int ?? 0) < ($1["index"] as? Int ?? 0)
        }
        var photos: [Photo] = []
        for page in ordered {
            let info = (page["imageinfo"] as? [[String: Any]])?.first ?? [:]
            guard allowed.contains(info["mime"] as? String ?? ""),
                  let thumbText = info["thumburl"] as? String, let thumb = URL(string: thumbText),
                  let fullText = (info["url"] as? String) ?? thumbText as String?, let full = URL(string: fullText),
                  thumb.scheme == "https", full.scheme == "https" else { continue }
            let file = page["title"] as? String ?? ""
            let title = file.replacingOccurrences(of: "File:", with: "").replacingOccurrences(of: "_", with: " ")
            let pageURL = URL(string: "https://commons.wikimedia.org/wiki/" + file.replacingOccurrences(of: " ", with: "_"))
            photos.append(Photo(id: thumbText, thumb: thumb, full: full, page: pageURL, title: title, source: "Wikimedia Commons"))
            if photos.count == 8 { break }
        }
        let matched = photos.filter { $0.title.localizedCaseInsensitiveContains(text) }
        let rest = photos.filter { !matched.contains($0) }
        return matched + rest
    }

    static func examples(for query: String, language: Language, side: String, english: Bool = false) async -> [ExampleLine] {
        let text = clean(query)
        guard !text.isEmpty else { return [] }
        let codes = [
            "de": "deu", "fr": "fra", "es": "spa", "ko": "kor", "ja": "jpn",
            "it": "ita", "pt": "por", "ru": "rus", "ar": "ara", "la": "lat",
        ]
        guard let foreign = codes[language.id] else { return [] }
        let chinese = side == "zh"
        let gloss = english ? "eng" : "cmn"
        let source = chinese ? gloss : foreign
        let target = chinese ? foreign : gloss
        guard let url = URL(string: "https://tatoeba.org/en/api_v0/search?" + form([
            "from": source, "to": target, "query": text, "orphans": "no", "unapproved": "no",
        ])) else { return [] }
        guard let json = await fetchJSON(url), let results = json["results"] as? [[String: Any]] else { return [] }
        let reading = text.unicodeScalars.allSatisfy { (0x3040...0x30FF).contains($0.value) || $0 == " " }
        var lines: [ExampleLine] = []
        var seen = Set<String>()
        for result in results {
            guard let pair = sentencePair(result, foreign: foreign, gloss: gloss) else { continue }
            let haystack = chinese ? pair.chinese : pair.foreign
            if !reading && !contains(haystack, text) { continue }
            let key = pair.chinese + "|" + pair.foreign
            if seen.contains(key) { continue }
            seen.insert(key)
            lines.append(ExampleLine(id: key, chinese: pair.chinese, pinyin: pair.pinyin, foreign: pair.foreign, fromWeb: true))
        }
        return lines.sorted { ($0.foreign.count < 6 ? 1 : 0, $0.foreign.count) < ($1.foreign.count < 6 ? 1 : 0, $1.foreign.count) }
            .prefix(4).map { $0 }
    }

    static func explain(query: String, language: Language, english: Bool = false) async -> [WebExplanation] {
        let text = clean(query)
        guard text.count >= 2 else { return [] }
        var jobs: [(host: String, source: String)] = [("zh.wikipedia.org", english ? "Chinese Wikipedia" : "中文維基百科")]
        let foreign: [String: (String, String, String)] = [
            "de": ("de.wikipedia.org", "德文維基百科", "German Wikipedia"),
            "fr": ("fr.wikipedia.org", "法文維基百科", "French Wikipedia"),
            "es": ("es.wikipedia.org", "西班牙文維基百科", "Spanish Wikipedia"),
            "ko": ("ko.wikipedia.org", "韓文維基百科", "Korean Wikipedia"),
            "ja": ("ja.wikipedia.org", "日文維基百科", "Japanese Wikipedia"),
            "it": ("it.wikipedia.org", "義大利文維基百科", "Italian Wikipedia"),
            "pt": ("pt.wikipedia.org", "葡萄牙文維基百科", "Portuguese Wikipedia"),
            "ru": ("ru.wikipedia.org", "俄文維基百科", "Russian Wikipedia"),
            "ar": ("ar.wikipedia.org", "阿拉伯文維基百科", "Arabic Wikipedia"),
            "la": ("la.wikipedia.org", "拉丁文維基百科", "Latin Wikipedia"),
        ]
        if let item = foreign[language.id] { jobs.append((item.0, english ? item.2 : item.1)) }
        jobs.append(("en.wikipedia.org", english ? "English Wikipedia" : "英文維基百科"))
        var found: [WebExplanation] = []
        for job in jobs {
            if let page = await wiki(host: job.host, query: text, source: job.source) {
                found.append(page)
            }
            if found.count == 3 { break }
        }
        return found
    }

    private struct Pair { let chinese, pinyin, foreign: String }

    private static func sentencePair(_ result: [String: Any], foreign code: String, gloss: String = "cmn") -> Pair? {
        let lang = result["lang"] as? String ?? ""
        let chineseSentence: [String: Any]?
        let foreignSentence: [String: Any]?
        if lang == gloss {
            chineseSentence = result
            foreignSentence = translation(result, code)
        } else if lang == code {
            foreignSentence = result
            chineseSentence = translation(result, gloss)
        } else {
            return nil
        }
        guard let chineseSentence, let foreignSentence else { return nil }
        let chinese = chineseText(chineseSentence)
        let foreign = plain(foreignSentence["text"] as? String ?? "")
        guard !chinese.traditional.isEmpty, !foreign.isEmpty else { return nil }
        return Pair(chinese: chinese.traditional, pinyin: chinese.pinyin, foreign: foreign)
    }

    private static func translation(_ result: [String: Any], _ lang: String) -> [String: Any]? {
        let groups = result["translations"] as? [Any] ?? []
        for group in groups {
            for item in group as? [[String: Any]] ?? [] where item["lang"] as? String == lang {
                if plain(item["text"] as? String ?? "").isEmpty { continue }
                return item
            }
        }
        return nil
    }

    private static func chineseText(_ sentence: [String: Any]) -> (traditional: String, pinyin: String) {
        let text = plain(sentence["text"] as? String ?? "")
        let script = sentence["script"] as? String ?? ""
        var traditional = script == "Hant" ? text : ""
        var pinyin = ""
        for item in sentence["transcriptions"] as? [[String: Any]] ?? [] {
            let value = plain(item["text"] as? String ?? "")
            let itemScript = item["script"] as? String ?? ""
            if itemScript == "Hant" || item["lang_tag"] as? String == "zh-Hant" {
                traditional = value.isEmpty ? traditional : value
            } else if item["type"] as? String == "transcription", itemScript == "Latn" {
                let html = unescape(item["html"] as? String ?? "")
                pinyin = plain(html).isEmpty ? value : plain(html)
            }
        }
        if traditional.isEmpty { traditional = text }
        return (traditional, pinyin)
    }

    private static func wiki(host: String, query: String, source: String) async -> WebExplanation? {
        guard let searchURL = URL(string: "https://\(host)/w/api.php?" + form([
            "action": "query", "list": "search", "srlimit": "4", "format": "json", "utf8": "1", "srsearch": query,
        ])), let search = await fetchJSON(searchURL),
              let hits = ((search["query"] as? [String: Any])?["search"] as? [[String: Any]]) else { return nil }
        guard let hit = hits.first(where: { contains(plain(($0["title"] as? String ?? "") + " " + ($0["snippet"] as? String ?? "")), query) }),
              let title = hit["title"] as? String else { return nil }
        var fields = [
            "action": "query", "format": "json", "utf8": "1", "redirects": "1",
            "prop": "extracts|info", "inprop": "url", "exintro": "1", "explaintext": "1", "exchars": "420",
            "titles": title,
        ]
        if host.hasPrefix("zh.") { fields["variant"] = "zh-hant" }
        guard let pageURL = URL(string: "https://\(host)/w/api.php?" + form(fields)),
              let page = await fetchJSON(pageURL),
              let pages = (page["query"] as? [String: Any])?["pages"] as? [String: Any],
              let first = pages.values.first as? [String: Any] else { return nil }
        let extract = plain(first["extract"] as? String ?? "")
        guard extract.count >= 20 else { return nil }
        return WebExplanation(
            id: host + title, source: source, title: first["title"] as? String ?? title,
            extract: extract, url: URL(string: first["fullurl"] as? String ?? "")
        )
    }

    private static func contains(_ text: String, _ query: String) -> Bool {
        if TextNorm.hasHan(query) || TextNorm.hasKana(query) || TextNorm.hasHangul(query) || TextNorm.hasArabic(query) || TextNorm.hasCyrillic(query) {
            return text.contains(query)
        }
        let folded = text.folding(options: [.caseInsensitive, .diacriticInsensitive], locale: .current)
        let needle = query.folding(options: [.caseInsensitive, .diacriticInsensitive], locale: .current)
        return folded.range(of: "(?<!\\w)\(NSRegularExpression.escapedPattern(for: needle))(?!\\w)", options: .regularExpression) != nil
    }

    private static func fetchJSON(_ url: URL) async -> [String: Any]? {
        var request = URLRequest(url: url, timeoutInterval: 12)
        request.setValue("DeZhDictionary/1.0 (iOS dictionary)", forHTTPHeaderField: "User-Agent")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        guard let (data, response) = try? await URLSession.shared.data(for: request),
              let http = response as? HTTPURLResponse, http.statusCode == 200,
              let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return nil }
        return json
    }

    private static func form(_ fields: [String: String]) -> String {
        fields.map { key, value in
            "\(key)=\(value.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? value)"
        }.joined(separator: "&")
    }

    private static func clean(_ value: String) -> String {
        String(value.filter { $0 >= " " && $0 != "\u{7f}" }.prefix(80)).trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private static func plain(_ value: String) -> String {
        unescape(value).replacingOccurrences(of: "<[^>]+>", with: "", options: .regularExpression)
            .replacingOccurrences(of: "\\s+", with: " ", options: .regularExpression)
            .trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private static func unescape(_ value: String) -> String {
        var text = value
        let named = [
            "amp": "&", "lt": "<", "gt": ">", "quot": "\"", "apos": "'", "nbsp": " ",
            "aacute": "á", "agrave": "à", "eacute": "é", "egrave": "è", "iacute": "í", "igrave": "ì",
            "oacute": "ó", "ograve": "ò", "uacute": "ú", "ugrave": "ù", "uuml": "ü", "ntilde": "ñ",
        ]
        if let regex = try? NSRegularExpression(pattern: "&#(x?)([0-9a-fA-F]+);|&([A-Za-z]+);") {
            let matches = regex.matches(in: text, range: NSRange(text.startIndex..., in: text)).reversed()
            for match in matches {
                guard let whole = Range(match.range, in: text) else { continue }
                let replacement: String
                if match.range(at: 3).location != NSNotFound, let range = Range(match.range(at: 3), in: text) {
                    replacement = named[String(text[range])] ?? String(text[whole])
                } else if let hexRange = Range(match.range(at: 1), in: text), let numRange = Range(match.range(at: 2), in: text) {
                    let hex = !text[hexRange].isEmpty
                    let number = Int(text[numRange], radix: hex ? 16 : 10) ?? 0
                    replacement = UnicodeScalar(number).map { String(Character($0)) } ?? ""
                } else {
                    replacement = String(text[whole])
                }
                text.replaceSubrange(whole, with: replacement)
            }
        }
        return text
    }
}
