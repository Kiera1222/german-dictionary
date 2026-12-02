import Combine
import Foundation

struct SavedWord: Identifiable, Codable, Hashable {
    let id: String
    let lang: String
    let kind: String
    let title: String
    let subtitle: String
    let entryId: Int?
    let lemma: String?
}

@MainActor
final class DictionaryModel: ObservableObject {
    @Published var language: Language
    @Published var english: Bool
    @Published var query = ""
    @Published var hits = SearchHits()
    @Published var article: Article?
    @Published var photos: [Photo] = []
    @Published var explanations: [WebExplanation] = []
    @Published var webExamples: [ExampleLine] = []
    @Published var loading = false
    @Published var missingDatabase = false
    @Published var history: [SavedWord] = []
    @Published var bookmarks: [SavedWord] = []
    @Published var notes: [String: String] = [:]
    @Published var showingSaved = false
    @Published var showingPurchase = false
    @Published var purchases = PurchaseStore()

    private var store: LexiconStore?
    private var searchTask: Task<Void, Never>?
    private let directory: String
    private let rememberedLanguageID: String
    private var offeredLanguage: Language?
    private var purchaseWatch: AnyCancellable?

    init() {
        let saved = UserDefaults.standard.string(forKey: "dict-lang") ?? "de"
        rememberedLanguageID = saved
        language = Language.find(Language.isFree(saved) ? saved : "de")
        english = UserDefaults.standard.bool(forKey: "dict-gloss-en")
        directory = DictionaryModel.resolveDirectory()
        loadLibrary()
        reopen()
        purchaseWatch = purchases.objectWillChange.sink { [weak self] _ in
            self?.objectWillChange.send()
            Task { @MainActor in self?.applyUnlock() }
        }
        Task { await refreshPurchases() }
    }

    func canUse(_ language: Language) -> Bool {
        purchases.unlocked || Language.isFree(language.id)
    }

    func selectLanguage(_ language: Language) {
        guard canUse(language) else {
            offeredLanguage = language
            showingPurchase = true
            return
        }
        setLanguage(language)
    }

    func refreshPurchases() async {
        await purchases.start()
        applyUnlock()
    }

    func buyUnlock() async {
        await purchases.purchase(english: english)
        applyUnlock()
    }

    func restoreUnlock() async {
        await purchases.restore(english: english)
        applyUnlock()
    }

    private func applyUnlock() {
        guard purchases.unlocked else { return }
        let target = offeredLanguage?.id ?? rememberedLanguageID
        showingPurchase = false
        if !Language.isFree(target), language.id != target {
            setLanguage(Language.find(target))
        }
    }

    var info: CatalogInfo { store?.info ?? CatalogInfo() }

    func setLanguage(_ language: Language) {
        guard language.id != self.language.id else { return }
        self.language = language
        UserDefaults.standard.set(language.id, forKey: "dict-lang")
        loadLibrary()
        reopen()
        article = nil
        photos = []
        explanations = []
        webExamples = []
        let text = query.trimmingCharacters(in: .whitespacesAndNewlines)
        if text.isEmpty {
            hits = SearchHits()
        } else {
            submit()
        }
    }

    func setEnglish(_ english: Bool) {
        guard english != self.english else { return }
        self.english = english
        UserDefaults.standard.set(english, forKey: "dict-gloss-en")
        loadLibrary()
        reopen()
        article = nil
        photos = []
        explanations = []
        webExamples = []
        let text = query.trimmingCharacters(in: .whitespacesAndNewlines)
        if text.isEmpty {
            hits = SearchHits()
        } else {
            submit()
        }
    }

    func say(_ zh: String, _ en: String) -> String { english ? en : zh }
    var mark: String { english ? language.code : language.seal }
    var foreignLabel: String { english ? language.englishName : language.foreign }
    var dictionaryName: String { english ? "\(language.englishName)–English" : "\(language.seal)漢字典" }
    var dictionarySub: String {
        let native = language.sub.components(separatedBy: " · ").first ?? language.sub
        return native + " · " + (english ? "English" : "中文")
    }
    var searchPrompt: String {
        english ? "Search \(language.englishName) or English" : "搜尋\(language.foreign)、中文或拼音"
    }
    func sourceName(_ source: String) -> String {
        guard english else { return source }
        let names = [
            "英文維基詞典": "English Wiktionary",
            "HanDeDict": "HanDeDict",
            "CFDICT": "CFDICT",
            "CC-CEDICT 西班牙文": "Spanish CC-CEDICT",
            "WikDict／維基詞典": "WikDict",
            "英文維基詞典的中阿對譯": "English Wiktionary",
            "CC-CEDICT 韓文對照": "Korean CC-CEDICT",
            "中文維基詞典": "Chinese Wiktionary",
            "中文維基百科": "Chinese Wikipedia",
            "英文維基百科": "English Wikipedia",
            "德文維基百科": "German Wikipedia",
            "法文維基百科": "French Wikipedia",
            "西班牙文維基百科": "Spanish Wikipedia",
            "韓文維基百科": "Korean Wikipedia",
            "日文維基百科": "Japanese Wikipedia",
            "義大利文維基百科": "Italian Wikipedia",
            "葡萄牙文維基百科": "Portuguese Wikipedia",
            "俄文維基百科": "Russian Wikipedia",
            "阿拉伯文維基百科": "Arabic Wikipedia",
            "拉丁文維基百科": "Latin Wikipedia",
        ]
        return names[source] ?? source
    }

    func scheduleSearch() {
        searchTask?.cancel()
        let text = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else {
            hits = SearchHits()
            article = nil
            return
        }
        searchTask = Task {
            try? await Task.sleep(nanoseconds: 180_000_000)
            guard !Task.isCancelled else { return }
            hits = store?.search(text) ?? SearchHits()
        }
    }

    func submit() {
        searchTask?.cancel()
        let text = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { return }
        hits = store?.search(text) ?? SearchHits()
        if english, let entry = hits.entries.first(where: \.exact) {
            openEntry(entry.id, title: entry.traditional, remember: true)
        } else if let lemma = hits.lemmas.first {
            openLemma(lemma.lemma, remember: true)
        } else if let entry = hits.entries.first ?? hits.pinyin.first ?? hits.fulltext.first {
            openEntry(entry.id, title: entry.traditional, remember: true)
        } else {
            openWeb(text, remember: true)
        }
    }

    func openLemma(_ lemma: String, remember: Bool) {
        guard let article = store?.lemmaArticle(lemma) else {
            openWeb(lemma, remember: remember)
            return
        }
        show(article, remember: remember)
    }

    func openEntry(_ id: Int, title: String, remember: Bool) {
        guard let article = store?.chineseArticle(id) else {
            openWeb(title, remember: remember)
            return
        }
        show(article, remember: remember)
    }

    func openSaved(_ item: SavedWord) {
        query = item.title
        if item.kind == "zh", let id = item.entryId {
            openEntry(id, title: item.title, remember: false)
        } else if let lemma = item.lemma {
            openLemma(lemma, remember: false)
        }
    }

    func toggleBookmark() {
        guard let article else { return }
        let item = saved(from: article)
        if let index = bookmarks.firstIndex(where: { $0.id == item.id }) {
            bookmarks.remove(at: index)
        } else {
            bookmarks.insert(item, at: 0)
        }
        persist()
    }

    func isSaved(_ article: Article) -> Bool {
        bookmarks.contains { $0.id == article.id }
    }

    func noteText() -> String {
        guard let article else { return "" }
        return notes[article.id] ?? ""
    }

    func updateNote(_ text: String) {
        guard let article else { return }
        if text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            notes.removeValue(forKey: article.id)
        } else {
            notes[article.id] = text
        }
        persist()
    }

    func copyText(for article: Article) -> String {
        var lines = [article.title]
        if !article.reading.isEmpty { lines.append(article.reading) }
        for group in article.groups {
            lines.append("")
            lines.append(group.pos)
            for (index, line) in group.lines.enumerated() {
                let gloss = article.kind == "zh" ? line.foreign : "\(line.traditional)  \(line.pinyin)"
                lines.append("\(index + 1). \(gloss)")
            }
        }
        let examples = article.examples.isEmpty ? webExamples : article.examples
        if !examples.isEmpty {
            lines.append("")
            lines.append(say("例句", "Examples"))
            for example in examples {
                if !example.chinese.isEmpty { lines.append(example.chinese) }
                if !example.pinyin.isEmpty { lines.append(example.pinyin) }
                lines.append(example.foreign)
            }
        }
        for item in explanations {
            lines.append("")
            lines.append(item.source)
            lines.append(item.extract)
        }
        return lines.joined(separator: "\n")
    }

    private func show(_ article: Article, remember: Bool) {
        self.article = article
        explanations = []
        webExamples = []
        photos = []
        if remember { rememberWord(saved(from: article)) }
        let query = article.title
        let side = article.kind == "zh" ? "zh" : "foreign"
        let needsExamples = article.examples.isEmpty
        loading = needsExamples
        Task {
            async let pictures = WebLookup.images(for: query)
            async let extra: [ExampleLine] = needsExamples ? WebLookup.examples(for: query, language: language, side: side, english: english) : []
            let loaded = await (pictures, extra)
            guard self.article?.id == article.id else { return }
            photos = loaded.0
            webExamples = loaded.1
            loading = false
        }
    }

    private func openWeb(_ text: String, remember: Bool) {
        let article = Article(
            id: "web:\(language.id):\(text)", kind: "web", title: text, reading: "",
            speech: TextNorm.hasHan(text) ? "zh-TW" : language.speech, speakText: text,
            groups: [], examples: [], related: [], entryId: nil, lemma: nil, note: say("線上釋義", "Web")
        )
        self.article = article
        photos = []
        explanations = []
        webExamples = []
        loading = true
        if remember { rememberWord(saved(from: article)) }
        let side = TextNorm.hasHan(text) && language.id != "ja" ? "zh" : "foreign"
        Task {
            async let words = WebLookup.explain(query: text, language: language, english: english)
            async let pictures = WebLookup.images(for: text)
            async let samples = WebLookup.examples(for: text, language: language, side: side, english: english)
            let loaded = await (words, pictures, samples)
            guard self.article?.id == article.id else { return }
            explanations = loaded.0
            photos = loaded.1
            webExamples = loaded.2
            loading = false
        }
    }

    private func saved(from article: Article) -> SavedWord {
        let subtitle: String
        if article.kind == "zh" {
            subtitle = article.groups.first?.lines.first?.foreign ?? article.reading
        } else {
            subtitle = article.groups.first?.lines.first?.traditional ?? article.note
        }
        return SavedWord(
            id: article.id, lang: language.id, kind: article.kind, title: article.title,
            subtitle: subtitle, entryId: article.entryId, lemma: article.lemma
        )
    }

    private func rememberWord(_ item: SavedWord) {
        history.removeAll { $0.id == item.id }
        history.insert(item, at: 0)
        if history.count > 30 { history.removeLast(history.count - 30) }
        persist()
    }

    private func reopen() {
        let store = LexiconStore(directory: directory, language: language, english: english)
        missingDatabase = !store.open(language)
        self.store = missingDatabase ? nil : store
    }

    private func loadLibrary() {
        history = decode("history")
        bookmarks = decode("bookmarks")
        notes = decodeNotes()
    }

    private func persist() {
        save("history", history)
        save("bookmarks", bookmarks)
        if let data = try? JSONEncoder().encode(notes) {
            UserDefaults.standard.set(data, forKey: key("notes"))
        }
    }

    private func key(_ name: String) -> String { "dict-ios-\(language.id)-\(english ? "en-" : "")\(name)" }

    private func decode(_ name: String) -> [SavedWord] {
        guard let data = UserDefaults.standard.data(forKey: key(name)) else { return [] }
        return (try? JSONDecoder().decode([SavedWord].self, from: data)) ?? []
    }

    private func decodeNotes() -> [String: String] {
        guard let data = UserDefaults.standard.data(forKey: key("notes")) else { return [:] }
        return (try? JSONDecoder().decode([String: String].self, from: data)) ?? [:]
    }

    private func save(_ name: String, _ value: [SavedWord]) {
        if let data = try? JSONEncoder().encode(value) {
            UserDefaults.standard.set(data, forKey: key(name))
        }
    }

    static func resolveDirectory() -> String {
        if let env = ProcessInfo.processInfo.environment["DICT_DATA"], !env.isEmpty { return env }
        let bundle = Bundle.main.resourceURL?.path ?? ""
        let bundled = (bundle as NSString).appendingPathComponent("dictionary.sqlite")
        if FileManager.default.fileExists(atPath: bundled) { return bundle }
        let dev = URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .appendingPathComponent("data").path
        if FileManager.default.fileExists(atPath: (dev as NSString).appendingPathComponent("dictionary.sqlite")) {
            return dev
        }
        return bundle
    }
}
