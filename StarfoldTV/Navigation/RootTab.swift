//
//  RootTab.swift
//  Starfold
//
//  Created by Jiawen Sun on 2026/11/12.
//

import Foundation
import StreamKit

enum TVEdition: String {
    case both, remote, cloud

    static var current: Self {
        let value = Bundle.main.object(forInfoDictionaryKey: "StarfoldTVEdition") as? String
        return value.flatMap(Self.init(rawValue:)) ?? .both
    }

    var allowsRemote: Bool { self != .cloud }
    var allowsCloud: Bool { self != .remote }
    func permits(_ target: StreamTarget) -> Bool {
        switch target {
        case .console: allowsRemote
        case .cloud: allowsCloud
        }
    }
}

enum RootTab: Hashable {
    case home
    case library
    case settings
    case search
}
