import SwiftUI

extension Color {
    static let paper = Color(red: 0.984, green: 0.969, blue: 0.941)
    static let desk = Color(red: 0.906, green: 0.878, blue: 0.831)
    static let ink = Color(red: 0.110, green: 0.098, blue: 0.082)
    static let seal = Color(red: 0.616, green: 0.173, blue: 0.173)
    static let pine = Color(red: 0.114, green: 0.290, blue: 0.220)
    static let muted = Color(red: 0.435, green: 0.404, blue: 0.361)
    static let line = Color(red: 0.894, green: 0.855, blue: 0.796)
}

struct SealMark: View {
    let text: String
    var body: some View {
        Text(text)
            .font(.system(size: 18, weight: .bold, design: .serif))
            .foregroundStyle(Color.paper)
            .frame(width: 36, height: 36)
            .background(Color.seal, in: RoundedRectangle(cornerRadius: 8, style: .continuous))
    }
}

struct SectionLabel: View {
    let title: String
    var body: some View {
        Text(title)
            .font(.system(size: 13, weight: .bold))
            .tracking(1.2)
            .foregroundStyle(Color.muted)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.top, 8)
    }
}
