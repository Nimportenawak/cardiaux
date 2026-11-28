import Foundation
import CoreMotion

// EarBridge: --capture (default) records 60 s of AirPods motion to CSV;
// --stream --url <base> --token <token> [--garmin] posts live samples to the backend;
// --garmin also forwards a Bluetooth heart-rate broadcast; --hr-scan lists broadcasters.
let args = CommandLine.arguments
func argValue(_ name: String) -> String? {
    guard let i = args.firstIndex(of: name), i + 1 < args.count else { return nil }
    return args[i + 1]
}
setvbuf(stdout, nil, _IOLBF, 0)

if args.contains("--hr-scan") {
    runHRScan()
}
if args.contains("--stream") {
    runStream()
}

/// --hr-scan: list Bluetooth heart-rate broadcasters for 30 s and print any readings.
func runHRScan() -> Never {
    let hr = HeartRateClient(scanOnly: true)
    hr.scanAll = args.contains("--all")
    hr.onState = { print($0) }
    hr.onBPM = { bpm, name in print("HR \(bpm) bpm from \(name)") }
    print("Scanning 30 s. On the Garmin, switch on Broadcast Heart Rate.")
    Timer.scheduledTimer(withTimeInterval: 30, repeats: false) { _ in print("Scan done."); exit(0) }
    withExtendedLifetime(hr) { RunLoop.main.run() }   // keep the Bluetooth client alive
    exit(0)
}

func runStream() -> Never {
    guard let base = argValue("--url"), let token = argValue("--token") else {
        print("ERROR: --stream needs --url <base url> --token <token>")
        exit(64)
    }
    let baseURL = base.hasSuffix("/") ? String(base.dropLast()) : base
    let bootTime = Date().timeIntervalSince1970 - ProcessInfo.processInfo.systemUptime
    let cfg = URLSessionConfiguration.ephemeral
    cfg.timeoutIntervalForRequest = 3
    cfg.timeoutIntervalForResource = 3
    let session = URLSession(configuration: cfg)

    func makeRequest(_ path: String, _ body: [String: Any]) -> URLRequest? {
        guard let url = URL(string: baseURL + path),
              let data = try? JSONSerialization.data(withJSONObject: body) else { return nil }
        var req = URLRequest(url: url, timeoutInterval: 3)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        req.httpBody = data
        return req
    }

    // All state below is touched on the main queue only.
    var samples: [[String: Double]] = []
    var dropped = 0
    var inFlight = false
    var sent = 0, failed = 0, lastStatus = 0, received = 0, receivedAtLastLine = 0
    var firstSample = false

    func postStatus(_ connected: Bool) {
        guard let req = makeRequest("/ingest/status", ["device": "airpods-pro-2", "connected": connected]) else { return }
        session.dataTask(with: req) { _, _, _ in }.resume()
    }

    final class StreamDelegate: NSObject, CMHeadphoneMotionManagerDelegate {
        let onChange: (Bool) -> Void
        init(_ f: @escaping (Bool) -> Void) { onChange = f }
        func headphoneMotionManagerDidConnect(_ m: CMHeadphoneMotionManager) { print("AirPods CONNECTED"); onChange(true) }
        func headphoneMotionManagerDidDisconnect(_ m: CMHeadphoneMotionManager) { print("AirPods DISCONNECTED"); onChange(false) }
    }
    let mgr = CMHeadphoneMotionManager()
    let delegate = StreamDelegate { postStatus($0) }
    mgr.delegate = delegate
    guard mgr.isDeviceMotionAvailable else {
        print("ERROR: headphone device motion not available on this Mac/OS.")
        exit(2)
    }
    print("Streaming to \(baseURL). Allow the Motion permission prompt if shown.")

    // --garmin: also read a Bluetooth heart-rate broadcast and post it to /live/hr (max 1/s).
    var hrClient: HeartRateClient? = nil
    var lastHRPost = Date.distantPast
    var lastBPM = 0
    if args.contains("--garmin") {
        // Default to Garmin devices only; override with --hr-name <text>, or --hr-name any.
        // --hr-id <uuid> pins one exact device (find it with --hr-scan). Without it, only devices
        // named Venu/Garmin are accepted (override with --hr-name <text>|any).
        let filter = argValue("--hr-name") ?? "venu|garmin"
        let pinned = argValue("--hr-id").flatMap { UUID(uuidString: $0) }
        if argValue("--hr-id") != nil && pinned == nil { print("ERROR: --hr-id is not a valid UUID"); exit(64) }
        print(pinned != nil ? "[garmin] pinned to device \(pinned!.uuidString)" : "[garmin] not pinned: accepting devices named \(filter)")
        let c = HeartRateClient(nameFilter: filter == "any" ? nil : filter, pinnedID: pinned)
        c.onState = { print("[garmin] \($0)") }
        c.onBPM = { bpm, _ in
            lastBPM = bpm
            guard Date().timeIntervalSince(lastHRPost) >= 1, (30...220).contains(bpm),
                  let req = makeRequest("/live/hr", ["bpm": bpm, "source": "garmin-ble"]) else { return }
            lastHRPost = Date()
            session.dataTask(with: req) { _, _, _ in }.resume()
        }
        hrClient = c
    }
    _ = hrClient

    mgr.startDeviceMotionUpdates(to: OperationQueue.main) { motion, error in
        if let error = error { print("ERROR: \(error.localizedDescription)"); return }
        guard let m = motion else { return }
        if !firstSample { firstSample = true; print("First sample received."); postStatus(true) }
        received += 1
        let a = m.userAcceleration, r = m.rotationRate, q = m.attitude.quaternion
        samples.append(["t": bootTime + m.timestamp, "ax": a.x, "ay": a.y, "az": a.z,
                        "rx": r.x, "ry": r.y, "rz": r.z,
                        "qx": q.x, "qy": q.y, "qz": q.z, "qw": q.w])
        if samples.count > 500 { samples.removeFirst(samples.count - 500); dropped += 1 }
    }

    Timer.scheduledTimer(withTimeInterval: 0.2, repeats: true) { _ in
        guard !inFlight, !samples.isEmpty else { return }
        let n = min(samples.count, 500)
        let batch = Array(samples.prefix(n))
        let dropped0 = dropped
        guard let req = makeRequest("/ingest/motion", ["device": "airpods-pro-2", "samples": batch]) else { return }
        inFlight = true
        session.dataTask(with: req) { _, resp, _ in
            DispatchQueue.main.async {
                inFlight = false
                let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
                lastStatus = code
                if code == 200 {
                    sent += n
                    let lost = min(n, max(0, dropped - dropped0))
                    samples.removeFirst(min(samples.count, n - lost))
                } else {
                    failed += 1  // keep buffer; retry on the next tick
                }
            }
        }.resume()
    }

    Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in
        let hz = received - receivedAtLastLine
        receivedAtLastLine = received
        if !firstSample { print("Waiting for AirPods motion data... sent=\(sent) failed=\(failed) last_http=\(lastStatus)"); return }
        print("rate=\(hz) Hz sent=\(sent) failed=\(failed) last_http=\(lastStatus)" + (lastBPM > 0 ? " garmin=\(lastBPM)" : ""))
    }
    withExtendedLifetime((hrClient, delegate, mgr)) { RunLoop.main.run() }   // keep clients alive
    exit(0)
}

// --- capture mode ---
// --seconds N overrides the 60 s default (for long validation captures).
let duration: TimeInterval = {
    if let i = args.firstIndex(of: "--seconds"), i + 1 < args.count, let v = Double(args[i + 1]), v > 0 { return v }
    return 60
}()
let captureDir = (Bundle.main.object(forInfoDictionaryKey: "EBCaptureDir") as? String)
    ?? FileManager.default.currentDirectoryPath + "/captures"
try? FileManager.default.createDirectory(atPath: captureDir, withIntermediateDirectories: true)

let fmt = DateFormatter(); fmt.dateFormat = "yyyyMMdd_HHmmss"
let path = "\(captureDir)/airpods_\(fmt.string(from: Date())).csv"
FileManager.default.createFile(atPath: path, contents: nil)
let fh = FileHandle(forWritingAtPath: path)!
fh.write("t,ax,ay,az,rx,ry,rz,qx,qy,qz,qw,loc\n".data(using: .utf8)!)

func say(_ s: String) { print(s) }

final class Delegate: NSObject, CMHeadphoneMotionManagerDelegate {
    func headphoneMotionManagerDidConnect(_ m: CMHeadphoneMotionManager) { say("AirPods CONNECTED") }
    func headphoneMotionManagerDidDisconnect(_ m: CMHeadphoneMotionManager) { say("AirPods DISCONNECTED") }
}

let mgr = CMHeadphoneMotionManager()
let delegate = Delegate()
mgr.delegate = delegate

guard mgr.isDeviceMotionAvailable else {
    say("ERROR: headphone device motion not available on this Mac/OS (needs macOS 14+ and supported AirPods).")
    exit(2)
}
say("Auth status: \(CMHeadphoneMotionManager.authorizationStatus().rawValue) (0 undetermined, 3 authorized, 1/2 denied)")
say("Connected now: \(mgr.isDeviceMotionActive ? "active" : "waiting")")
say("Starting updates. Allow the Motion permission prompt if shown. Wear the AirPods, connected to this Mac.")

var count = 0
var firstT: TimeInterval? = nil
var lastT: TimeInterval = 0
var started: Date? = nil
var buf = ""
let startWait = Date()

mgr.startDeviceMotionUpdates(to: OperationQueue.main) { motion, error in
    if let error = error {
        say("ERROR: \(error.localizedDescription)")
        return
    }
    guard let m = motion else { return }
    if started == nil { started = Date(); say("First sample received. Recording \(Int(duration)) s, sit still...") }
    let t = m.timestamp
    if firstT == nil { firstT = t }
    lastT = t
    count += 1
    let a = m.userAcceleration, r = m.rotationRate, q = m.attitude.quaternion
    buf += "\(t),\(a.x),\(a.y),\(a.z),\(r.x),\(r.y),\(r.z),\(q.x),\(q.y),\(q.z),\(q.w),\(m.sensorLocation.rawValue)\n"
    if count % 200 == 0 { fh.write(buf.data(using: .utf8)!); buf = "" }
}

Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in
    if let s = started {
        let el = Date().timeIntervalSince(s)
        let span = lastT - (firstT ?? lastT)
        let hz = span > 0 ? Double(count - 1) / span : 0
        say(String(format: "t=%2.0fs samples=%d measured=%.1f Hz", el, count, hz))
        if el >= duration {
            mgr.stopDeviceMotionUpdates()
            fh.write(buf.data(using: .utf8)!); fh.closeFile()
            say(String(format: "DONE. %d samples, measured rate %.2f Hz", count, hz))
            say("Saved: \(path)")
            exit(0)
        }
    } else if Date().timeIntervalSince(startWait) > 20 {
        fh.closeFile(); try? FileManager.default.removeItem(atPath: path)
        let st = CMHeadphoneMotionManager.authorizationStatus().rawValue
        if st == 1 || st == 2 {
            say("ERROR: Motion permission denied. System Settings > Privacy & Security > Motion & Fitness, enable EarBridge.")
        } else {
            say("No samples after 20 s. AirPods not connected to this Mac, not in ears, or unsupported model. Connect AirPods Pro 2 in Bluetooth settings and put them in.")
        }
        exit(3)
    } else {
        say("Waiting for AirPods motion data...")
    }
}
RunLoop.main.run()
