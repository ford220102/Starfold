//
//  AccountSettingsSection.swift
//  Starfold
//
//  Created by Jiawen Sun on 2026/11/12.
//

import StarfoldShared
import SwiftUI

struct AccountSettingsSection: View {
    let accounts: [AccountChoice]
    var membership: CloudMembershipEvidence = .unknown
    var isCheckingMembership = false
    var onRefreshMembership: () -> Void = {}

    let onSwitch: (AccountChoice) -> Void
    let onAdd: () -> Void
    let onSignOut: () -> Void

    var body: some View {
        Section("settings.account.header") {
            ForEach(accounts) { account in
                CheckmarkButton(isChecked: account.isActive, onSelect: { onSwitch(account) }) {
                    VStack(alignment: .leading) {
                        Text(verbatim: account.gamertag)
                        if account.isActive {
                            Text(isCheckingMembership ? CloudMembershipEvidence.checkingText : membership.statusText)
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                    }
                }
            }

            Button("settings.account.membership.refresh", action: onRefreshMembership)
                .disabled(isCheckingMembership)
            Text("settings.account.membership.note")
                .font(.caption)
                .foregroundStyle(.secondary)

            Button("settings.account.add") { onAdd() }

            Button("settings.account.signOut", role: .destructive) { onSignOut() }
        }
    }
}

#if DEBUG
#Preview {
    Form {
        AccountSettingsSection(
            accounts: PreviewObjectPool.accountChoices,
            onSwitch: { _ in },
            onAdd: {},
            onSignOut: {}
        )
    }
}
#endif
