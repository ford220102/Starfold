//
//  CloudAccess.swift
//  StarfoldShared
//
//  Created by Jiawen Sun on 2026/11/12.
//

import XboxKit

public enum CloudAccess: String, Equatable {
    case unknown
    case gamePass
    case entitled
    case freeToPlay
    case unavailable
}

/// Evidence from the authenticated cloud titles response, not an account
/// billing API. Never persist this as a verified membership across a refresh.
public enum CloudMembershipEvidence: Equatable {
    case unknown
    case ultimate
    case subscriptionUnspecified
    case otherEntitlement
    case freeToPlay

    static func classify(titles: [CloudTitle], isFreeToPlayOffering: Bool) -> Self {
        // A free offering contradicts a paid-tier claim. Do not elevate it
        // to an Ultimate badge, even if a title carries a subscription code.
        guard !isFreeToPlayOffering else { return .freeToPlay }
        if titles.contains(where: \.hasUltimateSubscriptionEntitlement) { return .ultimate }
        if titles.contains(where: \.hasSubscriptionEntitlement) { return .subscriptionUnspecified }
        if titles.contains(where: \.hasNonSubscriptionEntitlement) { return .otherEntitlement }
        if titles.contains(where: \.isFreeToPlay) { return .freeToPlay }
        return .unknown
    }

    var access: CloudAccess {
        switch self {
        case .ultimate, .subscriptionUnspecified: .gamePass
        case .otherEntitlement: .entitled
        case .freeToPlay: .freeToPlay
        case .unknown: .unknown
        }
    }
}
