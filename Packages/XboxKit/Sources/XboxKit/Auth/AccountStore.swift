//
//  AccountStore.swift
//  XboxKit
//
//  Created by Jiawen Sun on 2026/09/28.
//

import Foundation
import Synchronization

public struct AccountStore: Sendable {
    private let microsoftIdentity: MicrosoftIdentity
    private let secretStore: SecretStoring
    private let httpClient: HTTPClient
    private let now: @Sendable () -> Date
    private let accountKeyPrefix = "account."
    private let generations = AccountGenerations()

    // AccountStore is a value type, so copies must share the same lock.
    // Serializing credential writes with deletion prevents an older, suspended
    // refresh from recreating a removed account or replacing newer credentials.
    private final class AccountGenerations: Sendable {
        let values = Mutex<[String: UUID]>([:])
    }

    private var deviceCodeFlow: DeviceCodeFlow {
        .init(
            configuration: microsoftIdentity.deviceCodeConfiguration,
            httpClient: httpClient,
            now: now
        )
    }

    private var tokenClient: XboxLiveTokenClient {
        .init(microsoftIdentity: microsoftIdentity, httpClient: httpClient, now: now)
    }

    public init(
        microsoftClientID: String,
        secretStore: SecretStoring,
        httpClient: HTTPClient = HTTPClient(),
        now: @escaping @Sendable () -> Date = Date.init
    ) {
        self.microsoftIdentity = MicrosoftIdentity(clientID: microsoftClientID)
        self.secretStore = secretStore
        self.httpClient = httpClient
        self.now = now
    }

    public func beginSignIn() async throws -> DeviceCodePrompt {
        try await deviceCodeFlow.start()
    }

    public func completeSignIn(
        _ prompt: DeviceCodePrompt,
        onAuthorized: @Sendable () async -> Void = {}
    ) async throws -> XboxAccount {
        let microsoftToken = try await deviceCodeFlow.waitForToken(prompt)

        try Task.checkCancellation()
        await onAuthorized()
        try Task.checkCancellation()

        let userToken = try await tokenClient.userToken(
            microsoftAccessToken: microsoftToken.accessToken
        )
        try Task.checkCancellation()
        let webToken = try await tokenClient.securityToken(
            userToken: userToken,
            relyingParty: .xboxLive
        )
        guard let xuid = webToken.xuid else {
            throw URLError(.userAuthenticationRequired)
        }

        let stored = StoredAccount(
            xuid: xuid,
            gamertag: webToken.gamertag ?? xuid,
            microsoftAccountToken: microsoftToken,
            webToken: webToken
        )
        let generation = UUID()
        try generations.values.withLock { values in
            try Task.checkCancellation()
            try save(stored)
            values[stored.xuid] = generation
        }

        return makeXboxAccount(from: stored, generation: generation)
    }

    private func save(_ stored: StoredAccount) throws {
        try secretStore.write(try JSONEncoder().encode(stored), for: secretKey(for: stored.xuid))
    }

    private func secretKey(for xuid: String) -> String {
        accountKeyPrefix + xuid
    }

    private func makeXboxAccount(from storedAccount: StoredAccount, generation: UUID) -> XboxAccount {
        .init(
            storedAccount: storedAccount,
            deviceCodeFlow: deviceCodeFlow,
            tokenClient: tokenClient,
            persist: { account in
                try generations.values.withLock { values in
                    guard values[account.xuid] == generation else {
                        throw XboxAccountError.signInRequired
                    }
                    try save(account)
                }
            },
            now: now,
            isCurrent: {
                generations.values.withLock { $0[storedAccount.xuid] == generation }
            }
        )
    }

    public func restoreAccounts() -> [XboxAccount] {
        let keys = (try? secretStore.allKeys()) ?? []
        return keys.filter(isAccountKey)
            .compactMap(restoredAccount(key:))
            .sorted { $0.xuid < $1.xuid }
    }

    private func restoredAccount(key: String) -> XboxAccount? {
        generations.values.withLock { values in
            guard
                let secret = try? secretStore.read(key),
                let stored = try? JSONDecoder().decode(StoredAccount.self, from: secret),
                key == secretKey(for: stored.xuid)
            else {
                return nil
            }

            let generation = UUID()
            values[stored.xuid] = generation
            return makeXboxAccount(from: stored, generation: generation)
        }
    }

    private func isAccountKey(_ key: String) -> Bool {
        key.hasPrefix(accountKeyPrefix)
    }

    public func signOut(xuid: String) throws {
        try generations.values.withLock { values in
            // Keep the current generation usable if Keychain reports a failure.
            try secretStore.delete(secretKey(for: xuid))
            values[xuid] = nil
        }
    }
}
