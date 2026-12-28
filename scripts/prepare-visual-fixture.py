#!/usr/bin/env python3
"""Prepare disposable tvOS DEBUG simulator source: native UI, no stream runtime.

Never run on a working tree with release products; invoke in an ephemeral
checkout only. The workflow publishes PNGs and screen recordings, never the fixture app.
"""
from pathlib import Path
import json
import re

ROOT = Path.cwd()
PKG = ROOT / 'Packages/StreamKit'
SOURCES = PKG / 'Sources/StreamKit'
RTC = {
    'Connection/StreamRuntime.swift', 'Connection/XboxVideoDecoderFactory.swift',
    'Connection/PeerConnection.swift', 'Connection/FrameReceiver.swift',
    'Statistics/StatisticsCollector.swift', 'Audio/MacStereoAudioDevice.swift',
    'Audio/StereoAudioDevice.swift', 'Audio/StereoPlayout.swift',
}
EXCLUDED = RTC | {'Session/StreamController.swift', 'Input/InputSender.swift'}


def main():
    observed = {str(p.relative_to(SOURCES)) for p in SOURCES.rglob('*.swift')
                if re.search(r'\bLiveKitWebRTC\b|\bLKRTC\w*', p.read_text())}
    assert observed == RTC, (observed, RTC)
    assert all((SOURCES / p).is_file() for p in EXCLUDED)
    manifest = PKG / 'Package.swift'
    current = manifest.read_text()
    assert current.count('https://github.com/livekit/webrtc-xcframework.git') == 1
    assert current.count('"LiveKitWebRTC"') == 2
    resolved = ROOT/'Starfold.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved'
    pins = json.loads(resolved.read_text())['pins']
    assert len(pins) == 1 and pins[0]['identity'] == 'webrtc-xcframework'
    # No external package remains. Keep local XboxKit, same compiler option,
    # rendering resources and all other StreamKit sources.
    excludes = ',\n                '.join(json.dumps(p) for p in sorted(EXCLUDED))
    manifest.write_text('''// swift-tools-version: 6.2
// Visual QA only; no WebRTC, no real stream. Generated in a disposable checkout.
import PackageDescription
let package = Package(
    name: "StreamKit",
    platforms: [.macOS(.v26), .iOS(.v26), .visionOS(.v26), .tvOS(.v26)],
    products: [.library(name: "StreamKit", targets: ["StreamKit"])],
    dependencies: [.package(path: "../XboxKit")],
    targets: [.target(
        name: "StreamKit", dependencies: ["XboxKit"],
        exclude: [
                '''+excludes+'''
        ],
        resources: [.process("Rendering/StreamShaders.metal")],
        swiftSettings: [.enableUpcomingFeature("MemberImportVisibility")]
    )],
    swiftLanguageModes: [.v6]
)
''')
    # Removed sole package in disposable checkout. All other packages local.
    resolved.unlink()
    stub = SOURCES/'VisualFixtureStreaming.swift'
    assert not stub.exists()
    stub.write_text('''// Visual QA only. No stream implementation or transport exists here.
#if !os(tvOS) || !targetEnvironment(simulator) || !DEBUG
#error("Visual fixture is allowed only in a DEBUG tvOS simulator")
#endif
import XboxKit

public final class StreamRuntime: @unchecked Sendable {
    public init() {}
    public func setDirectStereo(_ isEnabled: Bool) {}
}

public actor StreamController {
    public nonisolated let updates: AsyncStream<StreamUpdate>
    private let continuation: AsyncStream<StreamUpdate>.Continuation
    public init(gssvClient: GSSVClient, target: StreamTarget, options: StreamOptions,
                transferToken: @escaping @Sendable () async throws -> String) {
        (updates, continuation) = AsyncStream.makeStream()
    }
    public func start(sink: VideoFrameReceiving, runtime: StreamRuntime) async {
        await stop(reason: .failed("Streaming disabled in visual QA"))
    }
    public func stop(reason: StreamEndReason) async {
        continuation.yield(.phase(.ended(reason)))
        continuation.finish()
    }
    public nonisolated func setGamepad(_ index: UInt8, state: GamepadState?) {}
    public func pressGuide() {}
    public func requestKeyframe() {}
    public func answerDialog(id: String, buttonIndex: Int) async {}
    public func answerKeyboard(id: String, text: String?) async {}
    public func announceTouchBundle(version: String, versionName: String) async {}
}
''')
    app = ROOT/'StarfoldTV/StarfoldTVApp.swift'
    s = app.read_text()
    a = 'AppDependencies(streamPlatform: StreamPlatform())\n        .makeAppViewModel()'
    assert s.count(a) == 1 and s.count('.task { await appViewModel.restore() }') == 1
    app.write_text(s.replace('import StarfoldShared', 'import Foundation\nimport StarfoldShared', 1)
                   .replace(a, 'PreviewObjectPool.appViewModel(signedIn: !ProcessInfo.processInfo.arguments.contains("--visual-welcome"))')
                   .replace('.task { await appViewModel.restore() }', ''))
    # Visual fixture can open the real native Settings view without simulating
    # a controller or communicating with a Microsoft account.
    root_view = ROOT/'StarfoldTV/Navigation/RootView.swift'
    rv = root_view.read_text()
    initial = '@State private var selectedTab = TVEdition.current == .cloud ? RootTab.library : RootTab.home'
    assert rv.count(initial) == 1
    rv = rv.replace(initial, '@State private var selectedTab = ProcessInfo.processInfo.arguments.contains("--visual-settings") ? RootTab.settings : (TVEdition.current == .cloud ? RootTab.library : RootTab.home)')
    task = '.task { createStreamPresenter() }'
    assert rv.count(task) == 1
    rv = rv.replace(task, task + '''
            .task {
                // Visual QA, not device interaction: advance the genuine tab
                // selection to show native Settings, then return to the start.
                guard ProcessInfo.processInfo.arguments.contains("--visual-tour") else { return }
                let startingTab = selectedTab
                try? await Task.sleep(for: .seconds(8))
                guard !Task.isCancelled else { return }
                selectedTab = .settings
                try? await Task.sleep(for: .seconds(8))
                guard !Task.isCancelled else { return }
                selectedTab = startingTab
            }''')
    root_view.write_text(rv.replace('import StarfoldShared', 'import Foundation\nimport StarfoldShared', 1))
    count = 0
    for p in (ROOT/'StarfoldTV').rglob('*.swift'):
        text = p.read_text()
        new, n = re.subn(r'(?m)^#if DEBUG(?=\n#Preview)', '#if DEBUG && compiler(>=6.4)', text)
        if n:
            p.write_text(new)
            count += n
    assert count >= 8
    print(f'VISUAL QA: {len(EXCLUDED)} streaming implementation files excluded; {count} preview macro guards; native UI and mock account retained.')

if __name__ == '__main__':
    main()
