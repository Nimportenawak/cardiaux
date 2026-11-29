import AppKit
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
    var connected = false
    var onStatus: ((String) -> Void)?

    func request(_ path: String, _ body: [String: Any]) -> URLRequest? {
        guard let u = URL(string: base + path), let d = try? JSONSerialization.data(withJSONObject: body) else { return nil }
        var r = URLRequest(url: u, timeoutInterval: 3)
        r.httpMethod = "POST"
        r.setValue("application/json", forHTTPHeaderField: "Content-Type")
        r.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        r.httpBody = d
        return r
    }
    func postStatus(_ on: Bool) {
        connected = on
        if let r = request("/ingest/status", ["device": "airpods-pro-2", "connected": on]) { session.dataTask(with: r).resume() }
    }
    func headphoneMotionManagerDidConnect(_ m: CMHeadphoneMotionManager) { postStatus(true) }
    func headphoneMotionManagerDidDisconnect(_ m: CMHeadphoneMotionManager) { postStatus(false) }

    func start() {
        mgr.delegate = self
        guard mgr.isDeviceMotionAvailable else { onStatus?("AirPods motion not available on this Mac"); return }
        mgr.startDeviceMotionUpdates(to: .main) { [weak self] m, _ in
            guard let self = self, let m = m else { return }
            if !self.connected { self.postStatus(true) }
            self.received += 1
            let a = m.userAcceleration, r = m.rotationRate, q = m.attitude.quaternion
            self.samples.append(["t": self.bootTime + m.timestamp, "ax": a.x, "ay": a.y, "az": a.z,
                                 "rx": r.x, "ry": r.y, "rz": r.z, "qx": q.x, "qy": q.y, "qz": q.z, "qw": q.w])
            if self.samples.count > 500 { self.samples.removeFirst(self.samples.count - 500) }
        }
        Timer.scheduledTimer(withTimeInterval: 0.2, repeats: true) { [weak self] _ in self?.flush() }
        Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in
            guard let self = self else { return }
            self.lastHz = self.received - self.lastCount; self.lastCount = self.received
            let s = self.lastHz > 0 ? "AirPods \(self.lastHz) Hz" : "Waiting for AirPods"
            print("\(s) sent=\(self.sent) failed=\(self.failed)")
            self.onStatus?(s)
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
