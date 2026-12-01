import Foundation

let data = CommandLine.arguments.dropFirst().first
    ?? URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        .appendingPathComponent("data").path

func expect(_ condition: Bool, _ message: String) {
    if !condition {
        fputs("失敗 \(message)\n", stderr)
        exit(1)
    }
}

let checks: [(String, String, String)] = [
    ("de", "Haus", "lemma"),
    ("de", "房子", "entry"),
    ("fr", "maison", "lemma"),
    ("es", "casa", "lemma"),
    ("ko", "집", "lemma"),
    ("ja", "ねこ", "lemma"),
    ("ja", "学校", "lemma"),
    ("it", "casa", "lemma"),
    ("pt", "casa", "lemma"),
    ("ru", "дом", "lemma"),
    ("la", "domus", "lemma"),
    ("ar", "كتاب", "lemma"),
]

for (lang, query, kind) in checks {
    let store = LexiconStore(directory: data, language: Language.find(lang))
    expect(store.open(Language.find(lang)), "打不開 \(lang)")
    let hits = store.search(query)
    if kind == "lemma" {
        let wanted = TextNorm.normForeign(lang, query)
        expect(hits.lemmas.contains { TextNorm.normForeign(lang, $0.lemma) == wanted }, "\(lang) \(query) 沒有詞條")
        let article = store.lemmaArticle(query)
        expect(TextNorm.normForeign(lang, article?.title ?? "") == wanted, "\(lang) \(query) 打不開詞條")
        expect(!(article?.groups.isEmpty ?? true), "\(lang) \(query) 沒有釋義")
        print("\(lang) \(query) → \(article?.groups.first?.lines.first?.traditional ?? "")")
    } else {
        expect(hits.entries.contains { $0.traditional == query }, "\(lang) \(query) 沒有中文詞目")
        let id = hits.entries.first { $0.traditional == query }!.id
        let article = store.chineseArticle(id)
        expect(article?.title == query, "\(lang) \(query) 中文詞條打不開")
        print("\(lang) \(query) → \(article?.groups.first?.lines.first?.foreign ?? "")")
    }
    store.close()
}
print("查詞通過")
