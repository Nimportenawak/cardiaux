import AppKit
import CoreAudio
import CoreMotion
import WebKit

// Cardiaux.app: one native macOS app that shows the Cardiaux interface and reads the
// AirPods motion sensor itself (CMHeadphoneMotionManager), streaming it to the server.
// Args: --url <app base, default http://127.0.0.1:8000> --token <ingest token, default localtest>

let argv = CommandLine.arguments
func arg(_ n: String) -> String? { guard let i = argv.firstIndex(of: n), i + 1 < argv.count else { return nil }; return argv[i + 1] }
let base = (arg("--url") ?? "http://127.0.0.1:8000").trimmingCharacters(in: CharacterSet(charactersIn: "/"))
let token = arg("--token") ?? "localtest"
setvbuf(stdout, nil, _IOLBF, 0)

final class AirPodsStreamer: NSObject, CMHeadphoneMotionManagerDelegate {
    let mgr = CMHeadphoneMotionManager()
    let session: URLSession = {
        let c = URLSessionConfiguration.ephemeral
        c.timeoutIntervalForRequest = 3
        return URLSession(configuration: c)
    }()
    let bootTime = Date().timeIntervalSince1970 - ProcessInfo.processInfo.systemUptime
    var samples: [[String: Double]] = []
    var inFlight = false
    var received = 0, sent = 0, failed = 0, lastHz = 0, lastCount = 0
    var onStatus: ((String) -> Void)?
    var lastSampleAt: TimeInterval = 0        // monotonic seconds of the last motion sample
    var audioSince: TimeInterval = 0          // when the AirPods became the output device
    var lastRestart: TimeInterval = -100
    var wasAirPods = false
    var lastState = ""

    func now() -> TimeInterval { ProcessInfo.processInfo.systemUptime }

    func request(_ path: String, _ body: [String: Any]) -> URLRequest? {
        guard let u = URL(string: base + path), let d = try? JSONSerialization.data(withJSONObject: body) else { return nil }
        var r = URLRequest(url: u, timeoutInterval: 3)
        r.httpMethod = "POST"
        r.setValue("application/json", forHTTPHeaderField: "Content-Type")
        r.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        r.httpBody = d
        return r
    }

    /// Name of the Mac's default audio output device (CoreAudio), nil if none.
    func outputDeviceName() -> String? {
        var dev = AudioObjectID(kAudioObjectUnknown)
        var size = UInt32(MemoryLayout<AudioObjectID>.size)
        var addr = AudioObjectPropertyAddress(mSelector: kAudioHardwarePropertyDefaultOutputDevice,
                                              mScope: kAudioObjectPropertyScopeGlobal,
                                              mElement: kAudioObjectPropertyElementMain)
        guard AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &addr, 0, nil, &size, &dev) == noErr,
              dev != kAudioObjectUnknown else { return nil }
        var nameRef: Unmanaged<CFString>?
        var nsize = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
        var naddr = AudioObjectPropertyAddress(mSelector: kAudioObjectPropertyName,
                                               mScope: kAudioObjectPropertyScopeGlobal,
                                               mElement: kAudioObjectPropertyElementMain)
        guard AudioObjectGetPropertyData(dev, &naddr, 0, nil, &nsize, &nameRef) == noErr, let ref = nameRef else { return nil }
        return ref.takeRetainedValue() as String
    }

    /// Work out the state (contract: no_airpods / not_supported / not_in_ears / streaming) and send it.
    func tick(hz: Int) {
        let t = now()
        let name = outputDeviceName()
        let isAirPods = name?.localizedCaseInsensitiveContains("AirPods") ?? false
        if isAirPods && !wasAirPods { audioSince = t }
        wasAirPods = isAirPods
        let fresh = lastSampleAt > 0 && t - lastSampleAt <= 1.5
        let active = mgr.isDeviceMotionActive
        var state: String
        if fresh { state = "streaming" }                              // samples in the last 1.5 s
        else if !isAirPods { state = "no_airpods" }                   // output device is not AirPods, no motion
        else if !mgr.isDeviceMotionAvailable { state = "not_supported" }   // AirPods but no motion sensor
        else { state = "not_in_ears" }                                // AirPods output, motion paused or no samples
        // Watchdog: AirPods connected but silent for 3 s -> restart motion updates (at most every 5 s).
        if isAirPods && !fresh && mgr.isDeviceMotionAvailable {
            let silentFor = t - max(lastSampleAt, audioSince)
            if silentFor > 3 && t - lastRestart > 5 {
                lastRestart = t
                print("watchdog: no samples for \(Int(silentFor)) s, restarting device-motion updates")
                mgr.stopDeviceMotionUpdates()
                startMotion()
            }
        }
        if state != lastState { print("state: \(lastState) -> \(state) (\(name ?? "no output"))"); lastState = state }
        postStatus(state, name: name, hz: state == "streaming" ? hz : 0, active: active || fresh)
        let label = (name ?? "AirPods").replacingOccurrences(of: "’s ", with: " ")
        switch state {
        case "streaming": onStatus?("\(label) connected · \(hz) Hz")
        case "not_in_ears": onStatus?("Put your AirPods in")
        case "not_supported": onStatus?("These headphones have no motion sensor")
        default: onStatus?("Connect your AirPods to this Mac")
        }
    }
    func postStatus(_ state: String, name: String?, hz: Int, active: Bool) {
        let body: [String: Any] = ["device": "airpods-pro-2", "app": "cardiaux-mac", "state": state,
                                   "device_name": name ?? NSNull(), "rate_hz": hz, "motion_active": active]
        if let r = request("/ingest/status", body) { session.dataTask(with: r).resume() }
    }
    // Connect / disconnect callbacks: report at once, not at the next second.
    func headphoneMotionManagerDidConnect(_ m: CMHeadphoneMotionManager) { tick(hz: lastHz) }
    func headphoneMotionManagerDidDisconnect(_ m: CMHeadphoneMotionManager) { lastSampleAt = 0; tick(hz: 0) }

    func startMotion() {
        mgr.startDeviceMotionUpdates(to: .main) { [weak self] m, _ in
            guard let self = self, let m = m else { return }
            self.lastSampleAt = self.now()
            self.received += 1
            let a = m.userAcceleration, r = m.rotationRate, q = m.attitude.quaternion
            self.samples.append(["t": self.bootTime + m.timestamp, "ax": a.x, "ay": a.y, "az": a.z,
                                 "rx": r.x, "ry": r.y, "rz": r.z, "qx": q.x, "qy": q.y, "qz": q.z, "qw": q.w])
            if self.samples.count > 500 { self.samples.removeFirst(self.samples.count - 500) }
        }
    }

    func start() {
        mgr.delegate = self
        if mgr.isDeviceMotionAvailable { startMotion() }
        Timer.scheduledTimer(withTimeInterval: 0.2, repeats: true) { [weak self] _ in self?.flush() }
        Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in
            guard let self = self else { return }
            self.lastHz = self.received - self.lastCount; self.lastCount = self.received
            print("AirPods \(self.lastHz) Hz sent=\(self.sent) failed=\(self.failed)")
            self.tick(hz: self.lastHz)
        }
    }
    func flush() {
        guard !inFlight, !samples.isEmpty else { return }
        let n = min(samples.count, 500)
        guard let r = request("/ingest/motion", ["device": "airpods-pro-2", "samples": Array(samples.prefix(n))]) else { return }
        inFlight = true
        session.dataTask(with: r) { [weak self] _, resp, _ in
            DispatchQueue.main.async {
                guard let self = self else { return }
                self.inFlight = false
                if (resp as? HTTPURLResponse)?.statusCode == 200 {
                    self.sent += n
                    self.samples.removeFirst(min(n, self.samples.count))
                } else { self.failed += 1 }
            }
        }.resume()
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate {
    var window: NSWindow!
    var web: WKWebView!
    let streamer = AirPodsStreamer()

    func applicationDidFinishLaunching(_ n: Notification) {
        let cfg = WKWebViewConfiguration()
        cfg.websiteDataStore = .default()
        web = WKWebView(frame: NSRect(x: 0, y: 0, width: 430, height: 880), configuration: cfg)
        web.navigationDelegate = self
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 430, height: 880),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
                          backing: .buffered, defer: false)
        window.titlebarAppearsTransparent = true
        window.title = "Cardiaux"
        window.contentView = web
        window.center()
        window.setFrameAutosaveName("CardiauxMain")
        window.makeKeyAndOrderFront(nil)
        if let u = URL(string: base + "/app/") { web.load(URLRequest(url: u)) }
        streamer.onStatus = { [weak self] s in self?.window.subtitle = s }
        streamer.start()
        NSApp.activate(ignoringOtherApps: true)
    }
    func webView(_ w: WKWebView, didFail nav: WKNavigation!, withError e: Error) { retry() }
    func webView(_ w: WKWebView, didFailProvisionalNavigation nav: WKNavigation!, withError e: Error) { retry() }
    func retry() {   // server not up yet: try again shortly
        window.subtitle = "Waiting for the Cardiaux server…"
        DispatchQueue.main.asyncAfter(deadline: .now() + 2) { [weak self] in
            if let u = URL(string: base + "/app/") { self?.web.load(URLRequest(url: u)) }
        }
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { true }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let delegate = AppDelegate()
app.delegate = delegate
app.run()
