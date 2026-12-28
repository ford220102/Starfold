//
//  AccountStoreTests.swift
//  XboxKitTests
//
//  Created by Jiawen Sun on 2026/11/12.
//

import Foundation
import Testing

@testable import XboxKit

struct AccountStoreTests {
    @Test
    func completeSignInWhenAuthorizationIsPendingOnceThenSavesAccount() async throws {
        // Given
        let server = XboxServerStub()
        server.on(.deviceCode, json: .dummyDeviceCodeResponse())
        server.on(.token, status: 400, json: #"{"error":"authorization_pending"}"#)
        server.on(
            .token,
            json: #"{"access_token":"msa-access","refresh_token":"msa-refresh","expires_in":3600}"#
        )
        server.on(.userAuthentication, json: .dummyXboxTokenResponse(token: "user"))
        server.on(
            .securityTokenAuthorization,
            json: .dummyXboxTokenResponse(token: "web", gamertag: "NovaPilot", xuid: "2535")
        )
        let store = makeStore(server: server)
        let prompt = try await store.beginSignIn()

        // When
        let account = try await store.completeSignIn(prompt)

        // Then
        #expect(prompt.userCode == "ABCD1234")
        #expect(account.xuid == "2535")
        #expect(await account.gamertag == "NovaPilot")
        #expect(server.requests(to: .token).count == 2)
        #expect(store.restoreAccounts().map(\.xuid) == ["2535"])
    }

    @Test
    func signOutWhileRequestIsInFlightPreventsTheDeletedAccountBeingRecreated() async throws {
        let secrets = InMemorySecretStore()
        let stored = StoredAccount(
            xuid: "2535",
            gamertag: "NovaPilot",
            microsoftAccountToken: .dummyExpiringInAnHour
        )
        try secrets.write(try JSONEncoder().encode(stored), for: "account.2535")
        let (entered, announce) = AsyncStream<Void>.makeStream()
        let (release, proceed) = AsyncStream<Void>.makeStream()
        let client = HTTPClient { _ in
            announce.yield(())
            for await _ in release { break }
            return .init(statusCode: 200, body: Data(String.dummyXboxTokenResponse(token: "user").utf8))
        }
        let store = AccountStore(microsoftClientID: .dummyClientID, secretStore: secrets, httpClient: client, now: ClockStub().nowProvider)
        let account = try #require(store.restoreAccounts().first)
        let operation = Task { try await account.webAuthorization() }
        defer { proceed.finish(); announce.finish(); operation.cancel() }

        for await _ in entered { break }
        try store.signOut(xuid: account.xuid)
        proceed.yield(())

        await #expect(throws: XboxAccountError.signInRequired) {
            _ = try await operation.value
        }
        #expect(try secrets.allKeys().isEmpty)
        #expect(store.restoreAccounts().isEmpty)
    }

    @Test
    func restoringNewAccountGenerationRejectsSupersededAccountInstance() async throws {
        let secrets = InMemorySecretStore()
        let stored = StoredAccount(
            xuid: "2535",
            gamertag: "NovaPilot",
            microsoftAccountToken: .dummyExpiringInAnHour
        )
        try secrets.write(try JSONEncoder().encode(stored), for: "account.2535")
        let server = XboxServerStub()
        let store = AccountStore(microsoftClientID: .dummyClientID, secretStore: secrets, httpClient: server.httpClient, now: ClockStub().nowProvider)
        let old = try #require(store.restoreAccounts().first)
        let new = try #require(store.restoreAccounts().first)

        await #expect(throws: XboxAccountError.signInRequired) { _ = try await old.webAuthorization() }
        #expect(server.requests.isEmpty)
        #expect(new.xuid == "2535")
        #expect(try secrets.allKeys() == ["account.2535"])
    }

    @Test
    func completeSignInWhenDeviceCodeExpiredThenThrowsExpired() async throws {
        // Given
        let server = XboxServerStub()
        server.on(.deviceCode, json: .dummyDeviceCodeResponse(userCode: "A"))
        server.on(.token, status: 400, json: #"{"error":"expired_token"}"#)
        let store = makeStore(server: server)
        let prompt = try await store.beginSignIn()

        // When / Then
        await #expect(throws: DeviceCodeError.expired) {
            _ = try await store.completeSignIn(prompt)
        }
    }
}

private extension AccountStoreTests {
    func makeStore(server: XboxServerStub) -> AccountStore {
        .init(
            microsoftClientID: .dummyClientID,
            secretStore: InMemorySecretStore(),
            httpClient: server.httpClient
        )
    }
}
