//
//  ControllerSettingsSection.swift
//  Starfold
//
//  Created by Jiawen Sun on 2026/11/12.
//

import StarfoldShared
import StreamKit
import SwiftUI

struct ControllerSettingsSection: View {
    @Bindable var settingsViewModel: SettingsViewModel

    var body: some View {
        Section("settings.controllers.header") {
            if settingsViewModel.isControllerMissing {
                Label("controller.status.disconnected", systemImage: "gamecontroller")
                    .foregroundStyle(.secondary)
                Button("controller.missing.checkAgain") { settingsViewModel.checkControllers() }
            } else {
                Label("controller.status.connected", systemImage: "checkmark.circle.fill")
                ForEach(settingsViewModel.connectedControllers) { row(for: $0) }
            }

            Text("controller.power.instructions")
                .foregroundStyle(.secondary)
            Text("controller.guide.instructions")
                .foregroundStyle(.secondary)

            Toggle("settings.controllers.rumble", isOn: $settingsViewModel.isRumbleEnabled)
        }
    }

    private func row(for controller: ConnectedController) -> some View {
        ControllerRow(
            name: controller.name,
            playerNumber: settingsViewModel.playerNumber(of: controller),
            batteryLevel: settingsViewModel.batteryLevel(of: controller)
        )
    }
}

#if DEBUG
#Preview {
    Form {
        ControllerSettingsSection(settingsViewModel: PreviewObjectPool.settingsViewModel)
    }
}
#endif
