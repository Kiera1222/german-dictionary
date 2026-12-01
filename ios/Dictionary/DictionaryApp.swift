import SwiftUI

@main
struct DictionaryApp: App {
    @StateObject private var model = DictionaryModel()

    var body: some Scene {
        WindowGroup {
            HomeView()
                .environmentObject(model)
                .preferredColorScheme(.light)
        }
    }
}
