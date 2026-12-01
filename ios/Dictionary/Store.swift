import Foundation
import SQLite3

struct LemmaHit: Identifiable, Hashable {
    var id: String { key }
    let lemma: String
    let key: String
    let count: Int
    let pos: String
    let preview: String
    let exact: Bool
}

struct EntryHit: Identifiable, Hashable {
    let id: Int
    let traditional: String
    let pinyin: String
    let gloss: String
    let exact: Bool
}

struct SearchHits {
    var lemmas: [LemmaHit] = []
    var entries: [EntryHit] = []
    var pinyin: [EntryHit] = []
    var fulltext: [EntryHit] = []
    var isEmpty: Bool { lemmas.isEmpty && entries.isEmpty && pinyin.isEmpty && fulltext.isEmpty }
}

struct GlossLine: Identifiable, Hashable {
    let id: String
    let traditional: String
    let pinyin: String
    let foreign: String
    let entryId: Int
    let long: Bool
}

struct GlossGroup: Identifiable, Hashable {
    var id: String { pos }
    let pos: String
    let lines: [GlossLine]
}

struct ExampleLine: Identifiable, Hashable {
    let id: String
    let chinese: String
    let pinyin: String
    let foreign: String
    let fromWeb: Bool
}

struct RelatedLink: Identifiable, Hashable {
    let id: String
    let title: String
    let subtitle: String
    let entryId: Int?
    let lemma: String?
}

struct Article: Identifiable, Hashable {
    let id: String
    let kind: String
    let title: String
    let reading: String
    let speech: String
    let speakText: String
    let groups: [GlossGroup]
    let examples: [ExampleLine]
    let related: [RelatedLink]
    let entryId: Int?
    let lemma: String?
    let note: String
}

struct CatalogInfo {
    var entries = 0
    var lemmas = 0
    var source = ""
}

final class LexiconStore {
    private var db: OpaquePointer?
    let directory: String
    private(set) var language: Language
    private(set) var english: Bool
    private(set) var info = CatalogInfo()

    init(directory: String, language: Language, english: Bool = false) {
        self.directory = directory
        self.language = language
        self.english = english
    }

    var isOpen: Bool { db != nil }

    func open(_ language: Language) -> Bool {
        close()
        self.language = language
        let filename = english ? "en-\(language.id).sqlite" : language.databaseName
        let path = (directory as NSString).appendingPathComponent(filename)
        guard FileManager.default.fileExists(atPath: path) else { return false }
        var handle: OpaquePointer?
        guard sqlite3_open_v2(path, &handle, SQLITE_OPEN_READONLY | SQLITE_OPEN_FULLMUTEX, nil) == SQLITE_OK else {
            return false
        }
        db = handle
        info = readMeta()
        return true
    }

    func close() {
        if let db { sqlite3_close(db) }
        db = nil
    }

    deinit { close() }

    func search(_ raw: String) -> SearchHits {
        let query = String(raw.trimmingCharacters(in: .whitespacesAndNewlines).prefix(80))
        var hits = SearchHits()
        guard !query.isEmpty, db != nil else { return hits }
        let lang = language.id
        if TextNorm.hasHangul(query), lang == "ko" {
            hits.lemmas = searchLemmas(TextNorm.normForeign(lang, query))
            return hits
        }
        if TextNorm.hasKana(query), lang == "ja" {
            hits.lemmas = searchLemmas(TextNorm.normJa(query))
            return hits
        }
        if TextNorm.hasCyrillic(query), lang == "ru" {
            hits.lemmas = searchLemmas(TextNorm.normForeign(lang, query))
            return hits
        }
        if TextNorm.hasArabic(query), lang == "ar" {
            hits.lemmas = searchLemmas(TextNorm.normForeign(lang, query))
            return hits
        }
        if TextNorm.hasHan(query) {
            let text = TextNorm.hanOnly(query)
            if english {
                if lang == "ja" || lang == "ko" {
                    hits.lemmas = searchLemmas(TextNorm.normForeign(lang, text))
                }
                return hits
            }
            hits.entries = mergeEntries([
                searchColumn("simplified", text, 40),
                searchColumn("traditional", text, 40),
            ])
            if lang == "ja" || lang == "ko" {
                hits.lemmas = searchLemmas(TextNorm.normForeign(lang, text))
            }
            return hits
        }
        let key = TextNorm.normForeign(lang, query)
        hits.lemmas = searchLemmas(key)
        if english {
            hits.entries = searchColumn("simplified", query.lowercased(), 40)
        } else if TextNorm.isPinyin(query), lang != "ja" {
            hits.pinyin = searchColumn("pinyin_plain", TextNorm.normPinyin(query), 16)
        }
        if hits.lemmas.isEmpty, hits.entries.isEmpty, key.count >= 3 {
            hits.fulltext = searchFulltext(key)
        }
        return hits
    }

    func lemmaArticle(_ raw: String) -> Article? {
        let key = TextNorm.normForeign(language.id, raw)
        guard !key.isEmpty, let stat = lemmaStat(key) else { return nil }
        let rows = query(
            """
            SELECT l.entry_id, l.sense_index, l.pos_id, e.traditional, e.simplified, e.pinyin, e.senses_json
            FROM lemmas l JOIN entries e ON e.id = l.entry_id
            WHERE l.lemma_key = ?
            ORDER BY CAST(json_extract(e.senses_json, '$[0].rank') AS REAL) DESC,
                     l.is_primary DESC,
                     CASE WHEN length(e.simplified) BETWEEN 2 AND 4 THEN 0
                          WHEN length(e.simplified) = 1 THEN 2 ELSE 1 END,
                     CASE WHEN e.senses_json LIKE '%"ex":[{%' THEN 0 ELSE 1 END,
                     length(e.simplified) ASC, e.simplified ASC
            LIMIT 72
            """,
            .text(key)
        )
        var grouped: [String: [GlossLine]] = [:]
        var groupRank: [String: Int] = [:]
        var flat: [(traditional: String, simplified: String, examples: [[String: Any]], parts: [(String, String)])] = []
        var seen = Set<String>()
        for row in rows {
            let senses = parseSenses(row[6])
            let index = Int(row[1]) ?? 0
            guard senses.indices.contains(index) else { continue }
            let sense = senses[index]
            let foreign = sense.parts.map(\.text).joined(separator: " · ")
            let fingerprint = row[4] + "|" + row[5] + "|" + foreign
            if seen.contains(fingerprint) { continue }
            seen.insert(fingerprint)
            let line = GlossLine(
                id: "\(row[0])-\(index)-\(foreign)",
                traditional: row[3],
                pinyin: TextNorm.pinyinSyllablesText(row[5]),
                foreign: foreign,
                entryId: Int(row[0]) ?? 0,
                long: row[3].count > 14
            )
            let pos = row[2].isEmpty ? sense.pos : row[2]
            grouped[pos, default: []].append(line)
            groupRank[pos] = max(groupRank[pos] ?? 0, sense.rank)
            flat.append((row[3], row[4], sense.examples, sense.parts))
        }
        let orderedPos = PartOfSpeech.order.enumerated().sorted { lhs, rhs in
            let left = groupRank[lhs.element] ?? 0
            let right = groupRank[rhs.element] ?? 0
            if left != right { return left > right }
            return lhs.offset < rhs.offset
        }.map(\.element)
        let groups = orderedPos.compactMap { pos -> GlossGroup? in
            guard let lines = grouped[pos], !lines.isEmpty else { return nil }
            return GlossGroup(pos: PartOfSpeech.label(pos, english: english), lines: lines)
        }
        let related = relatedLemmas(key)
        let reading = japaneseReading(key, parts: flat.flatMap(\.parts)) ?? stat.lemma
        let examples = collectExamples(flat.map { ($0.traditional, $0.examples) }, mark: stat.lemma)
        return Article(
            id: "de:\(language.id):\(key)",
            kind: "de",
            title: stat.lemma,
            reading: reading == stat.lemma ? "" : reading,
            speech: language.speech,
            speakText: stat.lemma,
            groups: groups,
            examples: examples,
            related: related,
            entryId: groups.first?.lines.first?.entryId,
            lemma: stat.lemma,
            note: ""
        )
    }

    func chineseArticle(_ entryId: Int) -> Article? {
        let rows = query(
            "SELECT id, traditional, simplified, pinyin, senses_json FROM entries WHERE id = ? LIMIT 1",
            .int(entryId)
        )
        guard let row = rows.first else { return nil }
        let senses = parseSenses(row[4])
        var grouped: [String: [GlossLine]] = [:]
        for (index, sense) in senses.enumerated() where !sense.parts.isEmpty {
            let foreign = sense.parts.map(\.text).joined(separator: " · ")
            let line = GlossLine(
                id: "\(entryId)-\(index)",
                traditional: row[1],
                pinyin: "",
                foreign: foreign,
                entryId: entryId,
                long: foreign.count > 18
            )
            grouped[sense.pos, default: []].append(line)
        }
        let groups = PartOfSpeech.order.compactMap { pos -> GlossGroup? in
            guard let lines = grouped[pos], !lines.isEmpty else { return nil }
            return GlossGroup(pos: PartOfSpeech.label(pos, english: english), lines: lines)
        }
        let examples = collectExamples([(row[1], senses.flatMap(\.examples))], mark: "")
        return Article(
            id: "zh:\(language.id):\(entryId)",
            kind: "zh",
            title: row[1],
            reading: TextNorm.pinyinSyllablesText(row[3]),
            speech: english ? "en-US" : "zh-TW",
            speakText: row[1],
            groups: groups,
            examples: examples,
            related: relatedChinese(entryId, senses),
            entryId: entryId,
            lemma: senses.first?.parts.first?.text,
            note: ""
        )
    }

    private struct LemmaStat { let lemma: String }
    private struct ParsedSense {
        var pos: String
        var parts: [(text: String, key: String)]
        var examples: [[String: Any]]
        var rank: Int
    }

    private func lemmaStat(_ key: String) -> LemmaStat? {
        let rows = query("SELECT lemma FROM lemma_stats WHERE lemma_key = ? LIMIT 1", .text(key))
        guard let row = rows.first else { return nil }
        return LemmaStat(lemma: row[0])
    }

    private func readMeta() -> CatalogInfo {
        var info = CatalogInfo()
        for row in query("SELECT key, value FROM meta", []) {
            if row[0] == "entries" { info.entries = Int(row[1]) ?? 0 }
            if row[0] == "lemmas" { info.lemmas = Int(row[1]) ?? 0 }
            if row[0] == "source" { info.source = row[1] }
        }
        return info
    }

    private func searchLemmas(_ key: String, limit: Int = 40) -> [LemmaHit] {
        guard !key.isEmpty else { return [] }
        return query(
            """
            SELECT lemma, lemma_key, cnt, pos_id, preview FROM lemma_stats
            WHERE lemma_key >= ? AND lemma_key < ?
            ORDER BY CASE WHEN lemma_key = ? THEN 0 ELSE 1 END, cnt DESC, length(lemma_key) ASC, lemma ASC
            LIMIT ?
            """,
            .text(key), .text(TextNorm.prefixHi(key)), .text(key), .int(limit)
        ).map { row in
            LemmaHit(
                lemma: row[0], key: row[1], count: Int(row[2]) ?? 0,
                pos: PartOfSpeech.label(row[3], english: english), preview: previewText(row[4]),
                exact: row[1] == key
            )
        }
    }

    private func searchColumn(_ column: String, _ term: String, _ limit: Int) -> [EntryHit] {
        guard ["simplified", "traditional", "pinyin_plain"].contains(column), !term.isEmpty else { return [] }
        let sql = """
        SELECT id, traditional, simplified, pinyin, pinyin_plain, senses_json FROM entries
        WHERE \(column) >= ? AND \(column) < ?
        ORDER BY CASE WHEN \(column) = ? THEN 0 ELSE 1 END, length(simplified) ASC, simplified ASC
        LIMIT ?
        """
        return query(sql, .text(term), .text(TextNorm.prefixHi(term)), .text(term), .int(limit)).map { row in
            let matched = column == "pinyin_plain" ? row[4] : (column == "traditional" ? row[1] : row[2])
            return EntryHit(
                id: Int(row[0]) ?? 0, traditional: row[1], pinyin: row[3],
                gloss: shortGloss(row[5]), exact: matched == term
            )
        }
    }

    private func mergeEntries(_ groups: [[EntryHit]]) -> [EntryHit] {
        var seen = Set<Int>()
        var merged: [EntryHit] = []
        for group in groups {
            for item in group where seen.insert(item.id).inserted {
                merged.append(item)
            }
        }
        return merged.sorted {
            ($0.exact ? 0 : 1, $0.traditional.count, $0.traditional, $0.id)
                < ($1.exact ? 0 : 1, $1.traditional.count, $1.traditional, $1.id)
        }.prefix(40).map { $0 }
    }

    private func searchFulltext(_ key: String) -> [EntryHit] {
        let parts = key.split(separator: " ").map(String.init).filter { $0.count >= 3 }.prefix(4)
        guard !parts.isEmpty else { return [] }
        let expr = parts.map { "\"\($0)\"*" }.joined(separator: " AND ")
        let ids = query("SELECT entry_id FROM gloss_fts WHERE gloss_fts MATCH ? ORDER BY rank LIMIT 40", .text(expr))
            .compactMap { Int($0[0]) }
        var unique: [Int] = []
        for id in ids where !unique.contains(id) {
            unique.append(id)
            if unique.count == 12 { break }
        }
        guard !unique.isEmpty else { return [] }
        let marks = Array(repeating: "?", count: unique.count).joined(separator: ",")
        let found = query(
            "SELECT id, traditional, simplified, pinyin, pinyin_plain, senses_json FROM entries WHERE id IN (\(marks))",
            unique.map { Bind.int($0) }
        )
        let byId = Dictionary(uniqueKeysWithValues: found.map { (Int($0[0]) ?? 0, $0) })
        return unique.compactMap { id in
            guard let row = byId[id] else { return nil }
            return EntryHit(id: id, traditional: row[1], pinyin: row[3], gloss: shortGloss(row[5]), exact: false)
        }
    }

    private func relatedLemmas(_ key: String) -> [RelatedLink] {
        let rows = query(
            """
            SELECT lemma, lemma_key, cnt, pos_id, preview FROM lemma_stats
            WHERE lemma_key > ? AND lemma_key < ? ORDER BY cnt DESC LIMIT 60
            """,
            .text(key), .text(TextNorm.prefixHi(key))
        )
        let minimum = language.id == "ja" || language.id == "ko" ? 1 : 3
        var related: [RelatedLink] = []
        for row in rows {
            let rest = String(row[1].dropFirst(key.count))
            if rest.isEmpty { continue }
            if !rest.hasPrefix(" "), rest.count < minimum { continue }
            if rest.count > 28 { continue }
            related.append(RelatedLink(
                id: row[1], title: row[0],
                subtitle: "\(PartOfSpeech.label(row[3], english: english)) · \(previewText(row[4]))",
                entryId: nil, lemma: row[0]
            ))
        }
        return related.sorted { ($0.id.filter { $0 == " " }.count, $0.id.count) < ($1.id.filter { $0 == " " }.count, $1.id.count) }
            .prefix(10).map { $0 }
    }

    private func relatedChinese(_ entryId: Int, _ senses: [ParsedSense]) -> [RelatedLink] {
        var keys: [String] = []
        for sense in senses {
            for part in sense.parts where !part.key.isEmpty && !keys.contains(part.key) {
                keys.append(part.key)
            }
        }
        guard !keys.isEmpty else { return [] }
        let marks = Array(repeating: "?", count: keys.count).joined(separator: ",")
        var counts: [String: Int] = [:]
        for row in query("SELECT lemma_key, cnt FROM lemma_stats WHERE lemma_key IN (\(marks))", keys.map { .text($0) }) {
            counts[row[0]] = Int(row[1]) ?? 0
        }
        let ranked = keys.sorted { counts[$0, default: 9999] < counts[$1, default: 9999] }
        var related: [RelatedLink] = []
        var seen: Set<Int> = [entryId]
        for key in ranked {
            let count = counts[key, default: 0]
            if count < 2 || count > 60 { continue }
            let rows = query(
                """
                SELECT e.id, e.traditional, e.pinyin, e.senses_json FROM lemmas l
                JOIN entries e ON e.id = l.entry_id
                WHERE l.lemma_key = ? AND e.id != ? GROUP BY e.id LIMIT 3
                """,
                .text(key), .int(entryId)
            )
            for row in rows {
                let id = Int(row[0]) ?? 0
                if seen.contains(id) { continue }
                seen.insert(id)
                related.append(RelatedLink(
                    id: "zh-\(id)", title: row[1],
                    subtitle: [row[2], shortGloss(row[3])].filter { !$0.isEmpty }.joined(separator: " · "),
                    entryId: id, lemma: nil
                ))
                if related.count >= 8 { return related }
            }
        }
        return related
    }

    private func japaneseReading(_ key: String, parts: [(String, String)]) -> String? {
        guard language.id == "ja" else { return nil }
        for part in parts where TextNorm.hasKana(part.0) && TextNorm.normJa(part.0) != key {
            return part.0
        }
        return nil
    }

    private func collectExamples(_ items: [(String, [[String: Any]])], mark: String) -> [ExampleLine] {
        var lines: [ExampleLine] = []
        var seen = Set<String>()
        for (traditional, examples) in items {
            for raw in examples {
                let chinese = (raw["t"] as? String).flatMap { $0.isEmpty ? nil : $0 } ?? traditional
                let german = raw["de"] as? String ?? ""
                let key = chinese + "|" + german
                if german.isEmpty || seen.contains(key) { continue }
                seen.insert(key)
                lines.append(ExampleLine(
                    id: key, chinese: chinese, pinyin: raw["py"] as? String ?? "",
                    foreign: german, fromWeb: false
                ))
                if lines.count == 8 { return lines }
            }
        }
        _ = mark
        return lines
    }

    private func shortGloss(_ json: String) -> String {
        var texts: [String] = []
        for sense in parseSenses(json) {
            for part in sense.parts where !part.text.isEmpty {
                texts.append(part.text)
                if texts.count == 3 { return texts.joined(separator: " · ") }
            }
            if !texts.isEmpty { break }
        }
        return texts.joined(separator: " · ")
    }

    private func previewText(_ json: String) -> String {
        guard let data = json.data(using: .utf8),
              let rows = try? JSONSerialization.jsonObject(with: data) as? [[String: Any]] else { return "" }
        return rows.prefix(3).compactMap { $0["t"] as? String }.filter { !$0.isEmpty }.joined(separator: "、")
    }

    private func parseSenses(_ json: String) -> [ParsedSense] {
        guard let data = json.data(using: .utf8),
              let rows = try? JSONSerialization.jsonObject(with: data) as? [[String: Any]] else { return [] }
        return rows.map { row in
            let parts = (row["parts"] as? [[String: Any]] ?? []).compactMap { part -> (String, String)? in
                let text = part["text"] as? String ?? ""
                guard !text.isEmpty else { return nil }
                return (text, part["key"] as? String ?? "")
            }
            return ParsedSense(
                pos: row["pos"] as? String ?? "none",
                parts: parts,
                examples: row["ex"] as? [[String: Any]] ?? [],
                rank: (row["rank"] as? NSNumber)?.intValue ?? 0
            )
        }
    }

    private enum Bind {
        case text(String)
        case int(Int)
    }

    private func query(_ sql: String, _ binds: Bind...) -> [[String]] {
        query(sql, binds)
    }

    private func query(_ sql: String, _ binds: [Bind]) -> [[String]] {
        guard let db else { return [] }
        var statement: OpaquePointer?
        guard sqlite3_prepare_v2(db, sql, -1, &statement, nil) == SQLITE_OK, let statement else { return [] }
        defer { sqlite3_finalize(statement) }
        let transient = unsafeBitCast(-1, to: sqlite3_destructor_type.self)
        for (offset, bind) in binds.enumerated() {
            let index = Int32(offset + 1)
            switch bind {
            case .text(let value):
                _ = value.withCString { sqlite3_bind_text(statement, index, $0, -1, transient) }
            case .int(let value):
                sqlite3_bind_int(statement, index, Int32(value))
            }
        }
        var rows: [[String]] = []
        let columns = sqlite3_column_count(statement)
        while sqlite3_step(statement) == SQLITE_ROW {
            var row: [String] = []
            for index in 0..<columns {
                if let text = sqlite3_column_text(statement, index) {
                    row.append(String(cString: text))
                } else {
                    row.append("")
                }
            }
            rows.append(row)
        }
        return rows
    }
}
