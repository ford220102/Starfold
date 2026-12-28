//
//  AppViewModel.swift
//  StarfoldShared
//
//  Created by Jiawen Sun on 2026/09/28.
//

import Foundation
import Observation
import StreamKit
import XboxKit
import os

@Observable
public final class AppViewModel: SigningIn, SessionControlling {
    public let settingsViewModel: SettingsViewModel
    public var isSignInExpired = false

    public var onPlayRequest: ((StreamTarget) -> Void)?

    public private(set) var sessionState: SessionState = .restoring
    public private(set) var accounts: [AccountSummary] = []
    public private(set) var activeAccountID: String?
    public private(set) var profile: XboxProfile?
    public private(set) var homeViewModel: HomeViewModel?
    public private(set) var libraryViewModel: LibraryViewModel?
    public private(set) var streamViewModel: StreamViewModel?
    public private(set) var streamPresentationRequest = 0

    private let accountService: AccountService
    private let libraryCache: LibraryCache
    private let streamDependencies: StreamDependencies
    private let log = Logger(category: .app)

    private var signedInAccounts: [String: SignedInAccount] = [:]
    private var loadTask: Task<Void, Never>?
    private var isActive = false
    private var consoleRefreshTask: Task<Void, Never>?
    private var playTask: Task<Void, Never>?
    private weak var streamHomeViewModel: HomeViewModel?
    private var sessionRevision = 0
    private var streamRequest = 0
    private var streamCleanupTask: Task<Void, Never>?
    private weak var stoppingStreamViewModel: StreamViewModel?

    public var signedInGamertag: String? {
        profile?.gamertag ?? accounts.first { $0.id == activeAccountID }?.gamertag
    }

    public var cloudMembershipEvidence: CloudMembershipEvidence {
        libraryViewModel?.membershipEvidence ?? .unknown
    }

    public var isCheckingCloudMembership: Bool {
        libraryViewModel?.isLoading ?? false
    }

    public func refreshCloudMembership() async {
        await libraryViewModel?.refresh()
    }

    public var controllerHub: ControllerHub {
        streamDependencies.controllerHub
    }

    var needsStreamRestartForSettings: Bool {
        streamViewModel?.needsRestartForSettings ?? false
    }

    private var preferences: Preferences {
        streamDependencies.preferences
    }

    public init(
        accountService: AccountService,
        libraryCache: LibraryCache,
        settingsViewModel: SettingsViewModel,
        streamDependencies: StreamDependencies
    ) {
        self.accountService = accountService
        self.libraryCache = libraryCache
        self.settingsViewModel = settingsViewModel
        self.streamDependencies = streamDependencies

        settingsViewModel.sessionController = self
    }

    public func restore() async {
        guard sessionState == .restoring else { return }
        let revision = sessionRevision
        let restored = await accountService.restoreAccounts()
        guard !Task.isCancelled, sessionState == .restoring, revision == sessionRevision else { return }
        signedInAccounts = .init(uniqueKeysWithValues: restored.map { ($0.id, $0) })
        accounts = restored.map(\.summary)

        let preferred = preferences.lastAccountID.flatMap { signedInAccounts[$0] } ?? restored.first
        activateOrShowWelcome(preferred)
    }

    private func activateOrShowWelcome(_ account: SignedInAccount?) {
        switch account {
        case let account?: activate(account)
        case nil:
            retireCurrentSession()
            preferences.lastAccountID = nil
            sessionState = .signedOut
        }
    }

    private func activate(_ account: SignedInAccount) {
        retireCurrentSession()
        activeAccountID = account.id
        preferences.lastAccountID = account.id
        sessionState = .signedIn
        profile = nil

        let homeViewModel = makeHomeViewModel(for: account)
        let libraryViewModel = makeLibraryViewModel(for: account)
        self.homeViewModel = homeViewModel
        self.libraryViewModel = libraryViewModel

        loadInBackground(account, homeViewModel: homeViewModel, libraryViewModel: libraryViewModel)

        restartConsoleRefresh()
    }

    // Account-scoped work must not outlive the account, even when a server
    // finishes a request after cancellation or the same XUID signs in again.
    private func retireCurrentSession() {
        sessionRevision += 1
        streamRequest += 1
        loadTask?.cancel()
        loadTask = nil
        consoleRefreshTask?.cancel()
        consoleRefreshTask = nil
        playTask?.cancel()
        playTask = nil
        _ = detachStream(preserveFrame: false)
        controllerHub.routeInput(toGame: false)
        activeAccountID = nil
        profile = nil
        homeViewModel = nil
        libraryViewModel = nil
        isSignInExpired = false
    }

    private func markSignInExpired(for revision: Int) {
        if revision == sessionRevision { isSignInExpired = true }
    }

    private func makeHomeViewModel(for account: SignedInAccount) -> HomeViewModel {
        let homeViewModel = HomeViewModel(
            accountID: account.id,
            consoleService: account.consoleService,
            libraryCache: libraryCache,
            clock: ContinuousClock()
        )
        let revision = sessionRevision
        homeViewModel.onSignInRequired = { [weak self] in self?.markSignInExpired(for: revision) }
        homeViewModel.onPlay = { [weak self] target in
            guard let self, self.sessionRevision == revision else { return }
            self.requestPlay(target)
        }
        homeViewModel.onRefreshAccount = { [weak self] in
            guard let self, self.sessionRevision == revision else { return }
            await self.refresh()
        }
        return homeViewModel
    }

    private func requestPlay(_ target: StreamTarget) {
        guard sessionState == .signedIn else { return }
        switch onPlayRequest {
        case let onPlayRequest?: onPlayRequest(target)
        case nil: playInBackground(target)
        }
    }

    private func playInBackground(_ target: StreamTarget) {
        playTask?.cancel()
        playTask = Task { await play(target) }
    }

    private func makeLibraryViewModel(for account: SignedInAccount) -> LibraryViewModel {
        let libraryViewModel = LibraryViewModel(
            accountID: account.id,
            cloudLibraryService: account.cloudLibraryService,
            preferences: preferences,
            libraryCache: libraryCache
        )
        let revision = sessionRevision
        libraryViewModel.onSignInRequired = { [weak self] in self?.markSignInExpired(for: revision) }
        libraryViewModel.onPlay = { [weak self] target in
            guard let self, self.sessionRevision == revision else { return }
            self.requestPlay(target)
        }
        return libraryViewModel
    }

    private func loadInBackground(
        _ account: SignedInAccount,
        homeViewModel: HomeViewModel,
        libraryViewModel: LibraryViewModel
    ) {
        loadTask?.cancel()
        let revision = sessionRevision
        loadTask = Task {
            async let profileLoad: Void = loadProfile(account, revision: revision)
            async let homeLoad: Void = homeViewModel.refresh()
            async let libraryLoad: Void = libraryViewModel.refresh()
            _ = await (profileLoad, homeLoad, libraryLoad)
        }
    }

    private func loadProfile(_ account: SignedInAccount, revision: Int) async {
        do {
            let profile = try await accountService.profile(of: account)
            guard !Task.isCancelled, revision == sessionRevision else { return }

            self.profile = profile

            updateGamertag(of: account, to: profile.gamertag)
        } catch XboxAccountError.signInRequired {
            guard !Task.isCancelled else { return }
            markSignInExpired(for: revision)
        } catch {
            log.error("Profile failed: \(String(describing: error))")
        }
    }

    private func updateGamertag(of account: SignedInAccount, to gamertag: String) {
        guard let index = accounts.firstIndex(where: { $0.id == account.id }) else { return }

        accounts[index].gamertag = gamertag
    }

    private func restartConsoleRefresh() {
        consoleRefreshTask?.cancel()
        consoleRefreshTask = nil

        guard isActive, let homeViewModel else { return }

        consoleRefreshTask = Task { await homeViewModel.keepConsolesFresh() }
    }

    public func makeSignInViewModel() -> SignInViewModel {
        .init(signInService: self, clock: ContinuousClock())
    }

    func beginSignIn() async throws -> DeviceCodePrompt {
        try await accountService.beginSignIn()
    }

    func completeSignIn(
        _ prompt: DeviceCodePrompt,
        onAuthorized: @escaping @MainActor () -> Void = {}
    ) async throws {
        let revision = sessionRevision
        let account = try await accountService.completeSignIn(prompt, onAuthorized: onAuthorized)
        signedInAccounts[account.id] = account

        accounts.removeAll { $0.id == account.id }
        accounts.append(account.summary)

        // The authorization has committed, but do not switch away from a
        // different account the user selected while this request was running.
        guard revision == sessionRevision else { return }
        activate(account)
    }

    public func switchAccount(to id: String) async {
        guard let account = signedInAccounts[id], id != activeAccountID else { return }

        activate(account)
    }

    @discardableResult
    public func signOut() -> Bool {
        guard let id = activeAccountID, let account = signedInAccounts[id] else { return false }

        do {
            try accountService.signOut(account)
        } catch {
            log.error("Unable to remove the saved account")
            return false
        }

        signedInAccounts[id] = nil
        accounts.removeAll { $0.id == id }
        libraryCache.removeLastFrames(for: id)
        activateOrShowWelcome(accounts.first.flatMap { signedInAccounts[$0.id] })
        return true
    }

    public func refresh() async {
        guard let homeViewModel, let libraryViewModel else { return }

        async let homeRefresh: Void = homeViewModel.refresh()
        async let libraryRefresh: Void = libraryViewModel.refresh()
        _ = await (homeRefresh, libraryRefresh)
    }

    public func setActive(_ active: Bool) {
        guard active != isActive else { return }

        isActive = active

        restartConsoleRefresh()
    }

    public func play(_ target: StreamTarget) async {
        let revision = sessionRevision
        guard sessionState == .signedIn, !Task.isCancelled else { return }
        if needsNewStream(for: target) {
            guard await startStream(target) else { return }
        }

        guard !Task.isCancelled, revision == sessionRevision else { return }
        requestStreamPresentation()
    }

    private func startStream(_ target: StreamTarget) async -> Bool {
        guard let account = activeAccount, !Task.isCancelled else { return false }
        let revision = sessionRevision
        streamRequest += 1
        let request = streamRequest

        await detachStream(preserveFrame: true)?.value
        // An older request may resume after a switch/sign-out, or after a
        // newer play request. Never reconnect its token or controller route.
        guard !Task.isCancelled, revision == sessionRevision, request == streamRequest else { return false }

        let streamViewModel = StreamViewModel(
            target: target,
            backdrop: backdrop(for: target),
            qualityOverride: qualityOverride(for: target),
            streamService: account.streamService,
            streamDependencies: streamDependencies
        )
        streamViewModel.onSignInRequired = { [weak self] in self?.markSignInExpired(for: revision) }
        streamViewModel.onRestart = { [weak self, weak streamViewModel] in
            guard let self, let streamViewModel, self.streamViewModel === streamViewModel,
                self.sessionRevision == revision else { return }
            await self.restartStream()
        }
        self.streamViewModel = streamViewModel
        streamHomeViewModel = homeViewModel

        streamViewModel.start()
        return true
    }

    private func detachStream(preserveFrame: Bool) -> Task<Void, Never>? {
        let previous = streamCleanupTask
        guard let ending = streamViewModel else { return previous }
        if preserveFrame { keepLastFrame(of: ending) }
        streamViewModel = nil
        streamHomeViewModel = nil
        return stopStream(ending, reason: .userStopped)
    }

    private func stopStream(_ ending: StreamViewModel, reason: StreamEndReason) -> Task<Void, Never> {
        if stoppingStreamViewModel === ending, let streamCleanupTask {
            return streamCleanupTask
        }
        let previous = streamCleanupTask
        // Wait for old cleanup before a subsequent stream can acquire the
        // shared renderer/controller runtime. Reuse an existing stop when a
        // background event and account transition affect the same stream.
        let stopping = Task {
            await previous?.value
            await ending.stop(reason)
        }
        streamCleanupTask = stopping
        stoppingStreamViewModel = ending
        return stopping
    }

    private func keepLastFrame(of streamViewModel: StreamViewModel) {
        guard
            case .console(let consoleID, _) = streamViewModel.target,
            streamViewModel.hasFirstFrame,
            let image = streamViewModel.renderer?.lastFrameImage()
        else {
            return
        }

        streamHomeViewModel?.recordLastFrame(image, console: consoleID)
    }

    private func backdrop(for target: StreamTarget) -> StreamBackdrop {
        let fallbackConsoleType = "XboxSeriesX"

        return switch target {
        case .console(let id, _):
            .console(type: homeViewModel?.console(id: id)?.consoleType ?? fallbackConsoleType)
        case .cloud(let titleID, _):
            .game(
                heroImage: libraryViewModel?.game(id: titleID)?.product
                    .flatMap { $0.heroImage ?? $0.titledHeroImage }
            )
        }
    }

    private func qualityOverride(for target: StreamTarget) -> StreamQuality? {
        let choice = StreamSettings(target: target, preferences: preferences).choice
        let allowed = AdaptiveQuality(target: target)
            .requestedQuality(for: choice, hasGamePass: libraryViewModel?.cloudAccess == .gamePass)
        return allowed != choice.requestedQuality ? allowed : nil
    }

    private func requestStreamPresentation() {
        guard streamViewModel != nil else { return }

        streamPresentationRequest += 1
    }

    public func restartStream() async {
        guard let target = streamViewModel?.target else { return }

        _ = await startStream(target)
    }

    private var activeAccount: SignedInAccount? {
        activeAccountID.flatMap { signedInAccounts[$0] }
    }

    public func endStream() async {
        streamRequest += 1
        await detachStream(preserveFrame: true)?.value
    }

    public func endStreamWhileAway() async {
        guard let streamViewModel else { return }

        keepLastFrame(of: streamViewModel)

        await stopStream(streamViewModel, reason: .leftApp).value
    }

    func needsNewStream(for target: StreamTarget) -> Bool {
        guard let streamViewModel, streamViewModel.target == target else { return true }

        return streamViewModel.hasEnded
    }
}
