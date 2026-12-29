#!/usr/bin/env python3
"""Prepare disposable tvOS DEBUG simulator source: native UI, no stream runtime.

Never run on a working tree with release products; invoke in an ephemeral
checkout only. The workflow publishes PNGs, not the fixture app.
"""
from pathlib import Path
import hashlib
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
    package_resolved = PKG/'Package.resolved'
    standalone_lock = json.loads(package_resolved.read_text())
    assert standalone_lock['pins'] == pins, 'Standalone and workspace WebRTC pins differ'
    assert standalone_lock['originHash'] == hashlib.sha256(manifest.read_bytes()).hexdigest()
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
    package_resolved.unlink()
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
    app.write_text(s.replace(a, 'PreviewObjectPool.appViewModel(signedIn: true)')
                   .replace('.task { await appViewModel.restore() }', ''))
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
