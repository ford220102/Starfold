//
//  SettingsView.swift
//  Starfold
//
//  Created by Jiawen Sun on 2026/11/12.
//

import StarfoldShared
import SwiftUI

struct SettingsView: View {
    @State private var isConfirmingSignOut = false
    @State private var signOutFailed = false
    @State private var isSigningOut = false

    let settingsViewModel: SettingsViewModel

    let onAddAccount: () -> Void

    var body: some View {
        Form {
            AccountSettingsSection(
                accounts: settingsViewModel.accountChoices,
                membership: settingsViewModel.cloudMembershipEvidence,
                isCheckingMembership: settingsViewModel.isCheckingCloudMembership,
                onRefreshMembership: { Task { await settingsViewModel.refreshCloudMembership() } },
                onSwitch: { switchAccount(to: $0) },
                onAdd: onAddAccount,
                onSignOut: { confirmSignOut() }
            )

            if signOutFailed {
                Section {
                    Text("settings.signOut.failed.title").font(.headline)
                    Text("settings.signOut.failed.message")
                }
            }

            QualitySettingsSection(settingsViewModel: settingsViewModel)

            if TVEdition.current.allowsCloud {
                CloudGamingSettingsSection(settingsViewModel: settingsViewModel)
            }

            PictureSettingsSection(settingsViewModel: settingsViewModel)

            ControllerSettingsSection(settingsViewModel: settingsViewModel)

            AppearanceSettingsSection(settingsViewModel: settingsViewModel)
        }
        .disabled(isSigningOut)
        .alert(
            "settings.signOut.confirmation \(settingsViewModel.signOutSubject)",
            isPresented: $isConfirmingSignOut
        ) {
            Button("settings.signOut.confirm", role: .destructive) {
                isSigningOut = true
                Task {
                    signOutFailed = !(await settingsViewModel.signOutAfterEndingStream())
                    isSigningOut = false
                }
            }

            Button("common.cancel", role: .cancel) {}
        }
    }

    private func switchAccount(to account: AccountChoice) {
        signOutFailed = false
        Task { await settingsViewModel.switchAccount(to: account) }
    }

    private func confirmSignOut() {
        signOutFailed = false
        isConfirmingSignOut = true
    }
}

#if DEBUG
#Preview {
    let app = PreviewObjectPool.appViewModel(signedIn: true)
    SettingsView(settingsViewModel: app.settingsViewModel, onAddAccount: {})
        .environment(app)
}
#endif
