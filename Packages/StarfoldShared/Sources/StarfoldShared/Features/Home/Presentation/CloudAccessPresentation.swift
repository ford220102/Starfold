//
//  CloudAccessPresentation.swift
//  StarfoldShared
//
//  Created by Jiawen Sun on 2026/11/12.
//

import SwiftUI

extension CloudAccess {
    public var statusText: LocalizedStringResource {
        switch self {
        case .gamePass: .init("home.cloud.status.available", bundle: .module)
        case .entitled: .init("home.cloud.status.entitled", bundle: .module)
        case .freeToPlay: .init("home.cloud.status.freeToPlay", bundle: .module)
        case .unavailable: .init("home.cloud.status.unavailable", bundle: .module)
        case .unknown: .init("home.cloud.status.loading", bundle: .module)
        }
    }

    public var statusColor: Color {
        switch self {
        case .gamePass, .entitled: .online
        case .freeToPlay: .standby
        case .unavailable, .unknown: .gray
        }
    }

    public var placeholderSymbol: String {
        switch self {
        case .unavailable: "cloud.slash.fill"
        case .gamePass, .entitled, .freeToPlay, .unknown: "cloud.fill"
        }
    }

    public func cardSubtitle(gameCount: Int) -> LocalizedStringResource? {
        switch self {
        case .gamePass, .entitled: .init("home.cloud.subtitle.gameCount \(gameCount)", bundle: .module)
        case .freeToPlay: .init("home.cloud.subtitle.freeToPlay", bundle: .module)
        case .unavailable: .init("home.cloud.subtitle.unavailable", bundle: .module)
        case .unknown: nil
        }
    }

    public func rowStatus(gameCount: Int) -> LocalizedStringResource {
        cardSubtitle(gameCount: gameCount) ?? statusText
    }
}

extension CloudMembershipEvidence {
    public var statusText: LocalizedStringResource {
        switch self {
        case .ultimate: .init("membership.ultimate", bundle: .module)
        case .subscriptionUnspecified: .init("membership.subscription", bundle: .module)
        case .otherEntitlement: .init("membership.otherEntitlement", bundle: .module)
        case .freeToPlay: .init("membership.freeToPlay", bundle: .module)
        case .unknown: .init("membership.unknown", bundle: .module)
        }
    }

    public static var checkingText: LocalizedStringResource {
        .init("membership.checking", bundle: .module)
    }
}
