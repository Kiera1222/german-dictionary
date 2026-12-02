import Foundation
import StoreKit

enum UnlockProduct {
    static let id = "com.kiera1222.dictionary.unlock"
}

@MainActor
final class PurchaseStore: ObservableObject {
    @Published private(set) var unlocked = false
    @Published private(set) var product: Product?
    @Published var status = ""

    private var updates: Task<Void, Never>?

    func start() async {
        updates?.cancel()
        updates = Task { await listen() }
        await refresh()
    }

    func refresh() async {
        product = try? await Product.products(for: [UnlockProduct.id]).first
        unlocked = await currentUnlock()
    }

    func purchase(english: Bool) async {
        if product == nil { await refresh() }
        guard let product else {
            status = english
                ? "This one-time purchase is not available from the App Store yet."
                : "App Store 還沒有提供這項永久買斷。"
            return
        }
        do {
            let result = try await product.purchase()
            switch result {
            case .success(let verification):
                let transaction = try verified(verification)
                await transaction.finish()
                unlocked = true
                status = ""
            case .userCancelled, .pending:
                break
            @unknown default:
                break
            }
        } catch {
            status = english ? "The purchase could not be completed." : "買斷沒有完成。"
        }
    }

    func restore(english: Bool) async {
        do {
            try await AppStore.sync()
            unlocked = await currentUnlock()
            status = unlocked
                ? ""
                : (english ? "No purchase was found for this Apple ID." : "這個 Apple ID 還沒有買斷紀錄。")
        } catch {
            status = english ? "The purchase could not be restored." : "無法還原購買。"
        }
    }

    func priceTitle(english: Bool) -> String {
        let name = english ? "Buy permanently" : "永久買斷"
        guard let product else { return name }
        return "\(name) \(product.displayPrice)"
    }

    private func listen() async {
        for await update in Transaction.updates {
            guard let transaction = try? verified(update) else { continue }
            await transaction.finish()
            unlocked = await currentUnlock()
        }
    }

    private func currentUnlock() async -> Bool {
        for await result in Transaction.currentEntitlements {
            guard let transaction = try? verified(result) else { continue }
            if transaction.productID == UnlockProduct.id, transaction.revocationDate == nil {
                return true
            }
        }
        return false
    }

    private func verified<T>(_ result: VerificationResult<T>) throws -> T {
        switch result {
        case .verified(let value):
            return value
        case .unverified:
            throw UnlockError.unverified
        }
    }
}

private enum UnlockError: Error {
    case unverified
}
