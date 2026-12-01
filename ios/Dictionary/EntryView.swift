import AVFoundation
import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

struct EntryView: View {
    @EnvironmentObject private var model: DictionaryModel
    @State private var note = ""
    @State private var selectedPhoto: Photo?

    var body: some View {
        Group {
            if let article = model.article {
                ScrollView {
                    VStack(alignment: .leading, spacing: 18) {
                        head(article)
                        tools(article)
                        if article.kind == "web" { webBody } else { glosses(article) }
                        examples(article)
                        photos
                        related(article)
                        notes(article)
                    }
                    .padding(20)
                }
            } else {
                ProgressView(model.say("正在查閱", "Looking up"))
            }
        }
        .background(Color.paper)
        #if os(iOS)
        .navigationBarTitleDisplayMode(.inline)
        #endif
        .onAppear { note = model.noteText() }
        .sheet(item: $selectedPhoto) { photo in
            PhotoViewer(photo: photo)
        }
    }

    private func head(_ article: Article) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(article.note.isEmpty ? model.foreignLabel : article.note)
                .font(.system(size: 13, weight: .bold))
                .foregroundStyle(Color.seal)
            Text(article.title)
                .font(.system(size: article.title.count > 12 ? 34 : 46, weight: .bold, design: TextNorm.hasArabic(article.title) || TextNorm.hasCyrillic(article.title) ? .default : .serif))
                .foregroundStyle(Color.ink)
                .environment(\.layoutDirection, TextNorm.hasArabic(article.title) ? .rightToLeft : .leftToRight)
                .fixedSize(horizontal: false, vertical: true)
            HStack(spacing: 10) {
                if !article.reading.isEmpty {
                    Text(article.reading).font(.system(size: 18, design: .serif)).foregroundStyle(Color.pine)
                }
                Button {
                    Speech.speak(article.speakText, language: article.speech)
                } label: {
                    Label(model.say("朗讀", "Speak"), systemImage: "speaker.wave.2")
                        .font(.system(size: 14, weight: .semibold))
                }
                .buttonStyle(.bordered)
            }
        }
    }

    private func tools(_ article: Article) -> some View {
        ScrollView(.horizontal, showsIndicators: false) {
        HStack(spacing: 8) {
            tool(model.say("複製", "Copy"), "doc.on.doc") {
                #if canImport(UIKit)
                UIPasteboard.general.string = model.copyText(for: article)
                #endif
            }
            if article.kind != "web" {
                tool(model.say("對調", "Swap"), "arrow.left.arrow.right") { swap(article) }
            }
            tool(model.isSaved(article) ? model.say("已收藏", "Saved") : model.say("收藏", "Save"), model.isSaved(article) ? "bookmark.fill" : "bookmark") {
                model.toggleBookmark()
            }
            ShareLink(item: model.copyText(for: article)) {
                Label(model.say("分享", "Share"), systemImage: "square.and.arrow.up")
                    .font(.system(size: 13, weight: .semibold))
            }
            .buttonStyle(.bordered)
        }
        }
    }

    private func glosses(_ article: Article) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            SectionLabel(title: model.say("釋義", "Gloss"))
            ForEach(article.groups) { group in
                Text(group.pos).font(.system(size: 15, weight: .bold)).foregroundStyle(Color.pine)
                ForEach(group.lines) { line in
                    Button {
                        if article.kind == "de" {
                            model.openEntry(line.entryId, title: line.traditional, remember: true)
                        } else if let lemma = line.foreign.split(separator: " · ").first {
                            model.openLemma(String(lemma), remember: true)
                        }
                    } label: {
                        let shown = article.kind == "de" ? line.traditional : line.foreign
                        VStack(alignment: .leading, spacing: 2) {
                            Text(shown)
                                .font(.system(size: line.long ? 17 : 22, weight: .semibold))
                                .foregroundStyle(Color.ink)
                                .multilineTextAlignment(TextNorm.hasArabic(shown) ? .trailing : .leading)
                                .environment(\.layoutDirection, TextNorm.hasArabic(shown) ? .rightToLeft : .leftToRight)
                            if article.kind == "de", !line.pinyin.isEmpty {
                                Text(line.pinyin).font(.system(size: 14, design: .serif)).foregroundStyle(Color.muted)
                            }
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }
                }
            }
        }
    }

    private var webBody: some View {
        VStack(alignment: .leading, spacing: 12) {
            SectionLabel(title: model.say("解釋", "Definition"))
            if model.loading && model.explanations.isEmpty {
                Text(model.say("正在從線上搜尋解釋與圖片。", "Searching the web for a definition and images.")).foregroundStyle(Color.muted)
            } else if model.explanations.isEmpty {
                Text(model.say("線上沒有找到這個字的解釋。", "No web definition found.")).foregroundStyle(Color.muted)
            } else {
                ForEach(model.explanations) { item in
                    VStack(alignment: .leading, spacing: 6) {
                        Text(model.sourceName(item.source)).font(.system(size: 13, weight: .bold)).foregroundStyle(Color.pine)
                        Text(item.title).font(.system(size: 18, weight: .semibold))
                        Text(item.extract).font(.system(size: 16)).foregroundStyle(Color.ink)
                        if let url = item.url {
                            Link(model.say("查看來源", "Source"), destination: url).font(.system(size: 14, weight: .semibold))
                        }
                    }
                }
            }
        }
    }

    private func examples(_ article: Article) -> some View {
        let lines = article.examples.isEmpty ? model.webExamples : article.examples
        return VStack(alignment: .leading, spacing: 12) {
            SectionLabel(title: model.say("例句", "Examples"))
            if lines.isEmpty {
                Text(model.loading ? model.say("正在搜尋例句…", "Looking up examples…") : model.say("沒有找到例句。", "No examples found.")).foregroundStyle(Color.muted)
            } else {
                if lines.contains(where: \.fromWeb) {
                    Text(model.say("例句來自 Tatoeba，授權 CC BY 2.0 FR，不存入字典。", "Examples from Tatoeba, licensed CC BY 2.0 FR. They are not stored in the dictionary."))
                        .font(.footnote).foregroundStyle(Color.muted)
                }
                ForEach(lines) { line in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(line.chinese).font(.system(size: 18, weight: .semibold))
                        if !line.pinyin.isEmpty {
                            Text(line.pinyin).font(.system(size: 14, design: .serif)).foregroundStyle(Color.muted)
                        }
                        Text(line.foreign)
                            .font(.system(size: 17))
                            .foregroundStyle(Color.pine)
                            .environment(\.layoutDirection, TextNorm.hasArabic(line.foreign) ? .rightToLeft : .leftToRight)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(12)
                    .background(Color.desk, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                }
            }
        }
    }

    private var photos: some View {
        VStack(alignment: .leading, spacing: 8) {
            SectionLabel(title: model.say("圖片", "Images"))
            Text(model.say("從線上搜尋，圖片不存入字典。", "Searched online. Images are not stored in the dictionary.")).font(.footnote).foregroundStyle(Color.muted)
            if model.photos.isEmpty {
                Text(model.say("線上沒有找到圖片。", "No images found.")).foregroundStyle(Color.muted)
            } else {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 10) {
                        ForEach(model.photos) { photo in
                            Button { selectedPhoto = photo } label: {
                                AsyncImage(url: photo.thumb) { image in
                                    image.resizable().scaledToFill()
                                } placeholder: {
                                    Color.desk
                                }
                                .frame(width: 148, height: 110)
                                .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                            }
                        }
                    }
                }
            }
        }
    }

    private func related(_ article: Article) -> some View {
        Group {
            if !article.related.isEmpty {
                VStack(alignment: .leading, spacing: 8) {
                    SectionLabel(title: model.say(article.kind == "de" ? "衍生" : "相關詞", "Related"))
                    ForEach(article.related) { item in
                        Button {
                            if let id = item.entryId {
                                model.openEntry(id, title: item.title, remember: true)
                            } else if let lemma = item.lemma {
                                model.openLemma(lemma, remember: true)
                            }
                        } label: {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(item.title).font(.system(size: 17, weight: .semibold)).foregroundStyle(Color.ink)
                                Text(item.subtitle).font(.system(size: 13)).foregroundStyle(Color.muted).lineLimit(2)
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                        }
                    }
                }
            }
        }
    }

    private func notes(_ article: Article) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            SectionLabel(title: model.say("筆記", "Notes"))
            TextField(model.say("寫下用法或想記住的句子", "Write a usage note or a sentence to remember"), text: $note, axis: .vertical)
                .lineLimit(3...6)
                .padding(12)
                .background(Color.white, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 12).stroke(Color.line))
                .onChange(of: note) { _, value in model.updateNote(value) }
                .onChange(of: article.id) { _, _ in note = model.noteText() }
        }
    }

    private func tool(_ title: String, _ icon: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Label(title, systemImage: icon).font(.system(size: 13, weight: .semibold))
        }
        .buttonStyle(.bordered)
    }

    private func swap(_ article: Article) {
        if article.kind == "de", let id = article.entryId {
            model.openEntry(id, title: article.groups.first?.lines.first?.traditional ?? article.title, remember: true)
        } else if let lemma = article.lemma {
            model.openLemma(lemma, remember: true)
        }
    }
}

struct PhotoViewer: View {
    let photo: Photo
    @EnvironmentObject private var model: DictionaryModel
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            VStack(spacing: 12) {
                AsyncImage(url: photo.full) { image in
                    image.resizable().scaledToFit()
                } placeholder: {
                    ProgressView()
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                Text([photo.title, photo.source].filter { !$0.isEmpty }.joined(separator: " · "))
                    .font(.footnote).foregroundStyle(Color.muted).multilineTextAlignment(.center)
                if let page = photo.page {
                    Link(model.say("查看來源", "Source"), destination: page)
                }
            }
            .padding()
            .background(Color.paper)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(model.say("關閉", "Close")) { dismiss() }
                }
            }
        }
    }
}

enum Speech {
    private static let speaker = AVSpeechSynthesizer()

    static func speak(_ text: String, language: String) {
        speaker.stopSpeaking(at: .immediate)
        let utterance = AVSpeechUtterance(string: text)
        utterance.voice = AVSpeechSynthesisVoice(language: language)
        speaker.speak(utterance)
    }
}
