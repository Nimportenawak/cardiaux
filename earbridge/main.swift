import Foundation
import CoreMotion

// EarBridge feasibility tool: record 60 s of AirPods motion to CSV, report measured Hz.
let duration: TimeInterval = 60
let captureDir = (Bundle.main.object(forInfoDictionaryKey: "EBCaptureDir") as? String)
    ?? FileManager.default.currentDirectoryPath + "/captures"
try? FileManager.default.createDirectory(atPath: captureDir, withIntermediateDirectories: true)

let fmt = DateFormatter(); fmt.dateFormat = "yyyyMMdd_HHmmss"
let path = "\(captureDir)/airpods_\(fmt.string(from: Date())).csv"
FileManager.default.createFile(atPath: path, contents: nil)
let fh = FileHandle(forWritingAtPath: path)!
fh.write("t,ax,ay,az,rx,ry,rz,qx,qy,qz,qw\n".data(using: .utf8)!)

setvbuf(stdout, nil, _IOLBF, 0)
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
    buf += "\(t),\(a.x),\(a.y),\(a.z),\(r.x),\(r.y),\(r.z),\(q.x),\(q.y),\(q.z),\(q.w)\n"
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
