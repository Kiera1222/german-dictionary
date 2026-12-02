import SwiftUI

struct HomeView: View {
    @EnvironmentObject private var model: DictionaryModel
    @State private var path: [String] = []

    var body: some View {
        NavigationStack(path: $path) {
            VStack(spacing: 0) {
                header
                languageBar
                if model.missingDatabase {
                    missing
                } else if model.showingSaved {
                    savedList
                } else if model.query.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                    recent
                } else {
                    results
                }
            }
            .background(Color.paper)
            .navigationDestination(for: String.self) { route in
                if route == "entry" {
                    EntryView()
                }
            }
        }
        .tint(Color.seal)
        .sheet(isPresented: $model.showingPurchase) {
            purchaseSheet
        }
    }

    private var purchaseSheet: some View {
        NavigationStack {
            VStack(alignment: .leading, spacing: 16) {
                Text(model.say("一次買斷", "One-time purchase"))
                    .font(.system(size: 13, weight: .bold))
                    .foregroundStyle(Color.seal)
                Text(model.say("永久買斷", "Unlock permanently"))
                    .font(.system(size: 32, weight: .bold, design: .serif))
                Text(model.say(
                    "德、法、西、韓、日可以免費使用。一次買斷後，意、葡、俄、阿、拉會永久開放。",
                    "German, French, Spanish, Korean, and Japanese stay free. One purchase permanently unlocks Italian, Portuguese, Russian, Arabic, and Latin."
                ))
                .foregroundStyle(Color.muted)
                if !model.purchases.status.isEmpty {
                    Text(model.purchases.status).foregroundStyle(Color.seal)
                }
                Button(model.purchases.priceTitle(english: model.english)) {
                    Task { await model.buyUnlock() }
                }
                .buttonStyle(.borderedProminent)
                .tint(Color.ink)
                Button(model.say("還原購買", "Restore purchase")) {
                    Task { await model.restoreUnlock() }
                }
                Spacer()
            }
            .padding(24)
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            .background(Color.paper)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(model.say("關閉", "Close")) { model.showingPurchase = false }
                }
            }
        }
        .presentationDetents([.medium])
    }

    private var header: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(spacing: 10) {
                SealMark(text: model.mark)
                VStack(alignment: .leading, spacing: 1) {
                    Text(model.dictionaryName).font(.system(size: 22, weight: .bold, design: .serif))
                    Text(model.dictionarySub).font(.system(size: 13)).foregroundStyle(Color.muted)
                }
                Spacer()
                Button(model.showingSaved ? model.say("查閱", "Search") : (model.bookmarks.isEmpty ? model.say("收藏", "Saved") : "\(model.say("收藏", "Saved")) \(model.bookmarks.count)")) {
                    model.showingSaved.toggle()
                }
                .font(.system(size: 15, weight: .semibold))
            }
            HStack(spacing: 8) {
                Image(systemName: "magnifyingglass").foregroundStyle(Color.muted)
                TextField(model.searchPrompt, text: $model.query)
                    #if os(iOS)
                    .textInputAutocapitalization(.never)
                    .submitLabel(.search)
                    #endif
                    .autocorrectionDisabled()
                    .onSubmit {
                        model.submit()
                        if model.article != nil { path.append("entry") }
                    }
                    .onChange(of: model.query) { _, _ in
                        model.showingSaved = false
                        model.scheduleSearch()
                    }
                if !model.query.isEmpty {
                    Button {
                        model.query = ""
                        model.hits = SearchHits()
                    } label: {
                        Image(systemName: "xmark.circle.fill").foregroundStyle(Color.muted)
                    }
                }
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 10)
            .background(Color.white, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).stroke(Color.line))
        }
        .padding(.horizontal, 16)
        .padding(.top, 8)
        .padding(.bottom, 12)
        .background(Color.desk)
    }

    private var languageBar: some View {
        HStack(alignment: .center, spacing: 8) {
            VStack(spacing: 4) {
                glossButton(model.english ? "Zh" : "漢", selected: !model.english) { model.setEnglish(false) }
                glossButton(model.english ? "En" : "英", selected: model.english) { model.setEnglish(true) }
            }
            .accessibilityElement(children: .contain)
            .accessibilityLabel(model.say("全部字典的釋義語言", "Gloss language for every dictionary"))
            VStack(alignment: .leading, spacing: 6) {
                languageRow(["de", "fr", "es", "ko", "ja"])
                languageRow(["it", "pt", "ru", "ar", "la"])
            }
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 10)
    }

    private func glossButton(_ title: String, selected: Bool, action: @escaping () -> Void) -> some View {
        Button(title, action: action)
            .font(.system(size: 14, weight: .bold))
            .frame(width: 36, height: 28)
            .background(selected ? Color.ink : Color.desk, in: RoundedRectangle(cornerRadius: 8, style: .continuous))
            .foregroundStyle(selected ? Color.paper : Color.muted)
    }

    private func languageRow(_ ids: [String]) -> some View {
        HStack(spacing: 8) {
            ForEach(ids, id: \.self) { id in
                let language = Language.find(id)
                Button(model.english ? language.code : language.seal) {
                    model.selectLanguage(language)
                }
                .font(.system(size: 14, weight: .bold))
                .padding(.horizontal, 12)
                .padding(.vertical, 7)
                .background(language.id == model.language.id ? Color.ink : Color.clear, in: Capsule())
                .foregroundStyle(language.id == model.language.id ? Color.paper : (model.canUse(language) ? Color.muted : Color.muted.opacity(0.45)))
                .overlay(alignment: .topTrailing) {
                    if !model.canUse(language) {
                        Image(systemName: "lock.fill")
                            .font(.system(size: 8))
                            .foregroundStyle(Color.muted)
                            .offset(x: 2, y: -2)
                    }
                }
            }
        }
    }

    private var recent: some View {
        List {
            if model.history.isEmpty {
                Text(model.english
                     ? "Type a \(model.language.englishName) or English word."
                     : "輸入\(model.language.foreign)、中文或拼音開始查閱。")
                    .foregroundStyle(Color.muted)
                    .listRowBackground(Color.paper)
            } else {
                Section(model.say("最近查閱", "Recent")) {
                    ForEach(model.history) { item in
                        Button {
                            model.openSaved(item)
                            path.append("entry")
                        } label: {
                            hitLabel(item.title, item.subtitle)
                        }
                    }
                }
            }
            if model.info.entries > 0 {
                Text(model.english
                     ? "\(model.info.entries.formatted()) English entries, \(model.info.lemmas.formatted()) \(model.language.englishName) words.\(model.info.source.isEmpty ? "" : " Source: \(model.sourceName(model.info.source)).")"
                     : "\(model.info.entries.formatted()) 條中文詞目，\(model.info.lemmas.formatted()) 個\(model.language.foreign)詞。\(model.info.source.isEmpty ? "" : "資料來自 \(model.info.source)。")")
                    .font(.footnote)
                    .foregroundStyle(Color.muted)
                    .listRowBackground(Color.paper)
            }
        }
        .scrollContentBackground(.hidden)
        .background(Color.paper)
    }

    private var savedList: some View {
        List {
            if model.bookmarks.isEmpty {
                Text(model.say("還沒有收藏。", "Nothing saved yet.")).foregroundStyle(Color.muted).listRowBackground(Color.paper)
            } else {
                ForEach(model.bookmarks) { item in
                    Button {
                        model.openSaved(item)
                        path.append("entry")
                    } label: {
                        hitLabel(item.title, item.subtitle)
                    }
                }
            }
        }
        .scrollContentBackground(.hidden)
    }

    private var results: some View {
        List {
            resultSection(model.foreignLabel, model.hits.lemmas.map { ($0.lemma, "\($0.pos)  \($0.preview)", $0.lemma, nil as Int?) })
            resultSection(model.english ? "English" : "中文", (model.hits.entries + model.hits.pinyin + model.hits.fulltext).map {
                ($0.traditional, [$0.pinyin, $0.gloss].filter { !$0.isEmpty }.joined(separator: "  "), nil as String?, $0.id)
            })
            if model.hits.isEmpty {
                Text(model.say("詞庫沒有這個字。按搜尋可看線上釋義。", "Not in the dictionary. Search to see a web definition."))
                    .foregroundStyle(Color.muted)
                    .listRowBackground(Color.paper)
            }
        }
        .scrollContentBackground(.hidden)
    }

    private func resultSection(_ title: String, _ rows: [(String, String, String?, Int?)]) -> some View {
        Group {
            if !rows.isEmpty {
                Section(title) {
                    ForEach(Array(rows.enumerated()), id: \.offset) { _, row in
                        Button {
                            if let lemma = row.2 {
                                model.openLemma(lemma, remember: true)
                            } else if let id = row.3 {
                                model.openEntry(id, title: row.0, remember: true)
                            }
                            path.append("entry")
                        } label: {
                            hitLabel(row.0, row.1)
                        }
                    }
                }
            }
        }
    }

    private func hitLabel(_ title: String, _ subtitle: String) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(title).font(.system(size: 20, weight: .semibold)).foregroundStyle(Color.ink)
            if !subtitle.isEmpty {
                Text(subtitle).font(.system(size: 14)).foregroundStyle(Color.muted).lineLimit(2)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.vertical, 4)
    }

    private var missing: some View {
        VStack(spacing: 10) {
            Text(model.english ? "The \(model.language.englishName) dictionary is not installed." : "還沒有\(model.language.name)的詞庫")
                .font(.system(size: 22, weight: .bold, design: .serif))
            Text(model.say("重新用 Xcode 編譯時，會從電腦上的 data 資料夾帶進詞庫。", "Rebuild in Xcode to copy the dictionary from the data folder."))
                .font(.system(size: 15))
                .foregroundStyle(Color.muted)
                .multilineTextAlignment(.center)
        }
        .padding(28)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}
