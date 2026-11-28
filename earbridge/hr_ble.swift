import CoreBluetooth
import Foundation

/// Reads a standard Bluetooth LE Heart Rate monitor (service 0x180D, measurement 0x2A37),
/// e.g. a Garmin watch with "Broadcast Heart Rate" switched on.
final class HeartRateClient: NSObject, CBCentralManagerDelegate, CBPeripheralDelegate {
    static let hrService = CBUUID(string: "180D")
    static let hrMeasurement = CBUUID(string: "2A37")

    private var central: CBCentralManager!
    private var peripheral: CBPeripheral?
    private let scanOnly: Bool
    private let nameFilter: String?   // only connect to devices whose name contains this (case-insensitive)
    private let pinnedID: UUID?       // if set, connect to this exact device and nothing else
    private var seen = Set<UUID>()
    var onBPM: ((Int, String) -> Void)?
    var onState: ((String) -> Void)?

    var scanAll = false   // scan every BLE device (some watches do not advertise 180D)

    init(scanOnly: Bool = false, nameFilter: String? = nil, pinnedID: UUID? = nil) {
        self.scanOnly = scanOnly
        self.pinnedID = pinnedID
        self.nameFilter = nameFilter?.lowercased()
        super.init()
        central = CBCentralManager(delegate: self, queue: .main)
    }

    func centralManagerDidUpdateState(_ c: CBCentralManager) {
        switch c.state {
        case .poweredOn:
            onState?("Bluetooth on, scanning for heart-rate broadcasts (service 180D)...")
            // Already-connected monitors (paired by the system) do not advertise.
            for p in c.retrieveConnectedPeripherals(withServices: [Self.hrService]) {
                onState?("Found connected heart-rate device: \(p.name ?? "unnamed")")
                if !scanOnly && matches(p) { connect(p) }
            }
            c.scanForPeripherals(withServices: scanAll ? nil : [Self.hrService],
                                 options: [CBCentralManagerScanOptionAllowDuplicatesKey: false])
        case .unauthorized:
            onState?("ERROR: Bluetooth permission denied. System Settings > Privacy & Security > Bluetooth, allow EarBridge.")
        case .poweredOff:
            onState?("ERROR: Bluetooth is off on this Mac.")
        default:
            onState?("Bluetooth state: \(c.state.rawValue)")
        }
    }

    func centralManager(_ c: CBCentralManager, didDiscover p: CBPeripheral,
                        advertisementData: [String: Any], rssi RSSI: NSNumber) {
        guard seen.insert(p.identifier).inserted else { return }
        let name = p.name ?? (advertisementData[CBAdvertisementDataLocalNameKey] as? String) ?? "unnamed"
        if scanAll {
            let svcs = (advertisementData[CBAdvertisementDataServiceUUIDsKey] as? [CBUUID] ?? []).map { $0.uuidString }
            do { onState?("device: \(name)  id=\(p.identifier.uuidString)  RSSI \(RSSI)  services=\(svcs)") }
            return
        }
        let ok = matches(p, name)
        onState?("Heart-rate broadcaster found: \(name)  id=\(p.identifier.uuidString)  RSSI \(RSSI)"
                 + (scanOnly ? "" : (ok ? "  <- using this one" : "  - ignored")))
        if !scanOnly && ok && peripheral == nil { connect(p) }
    }

    private func matches(_ p: CBPeripheral, _ advName: String? = nil) -> Bool {
        if let id = pinnedID { return p.identifier == id }   // pinned: exact device only
        guard let f = nameFilter else { return true }
        let n = (advName ?? p.name ?? "").lowercased()
        return f.split(separator: "|").contains { n.contains($0) }   // "venu|garmin" = either
    }

    private func connect(_ p: CBPeripheral) {
        peripheral = p
        p.delegate = self
        central.stopScan()
        central.connect(p, options: nil)
    }

    func centralManager(_ c: CBCentralManager, didConnect p: CBPeripheral) {
        onState?("Connected to \(p.name ?? "heart-rate device")")
        p.discoverServices([Self.hrService])
    }

    func centralManager(_ c: CBCentralManager, didDisconnectPeripheral p: CBPeripheral, error: Error?) {
        onState?("Heart-rate device disconnected, scanning again")
        peripheral = nil
        seen.removeAll()
        c.scanForPeripherals(withServices: [Self.hrService], options: nil)
    }

    func centralManager(_ c: CBCentralManager, didFailToConnect p: CBPeripheral, error: Error?) {
        onState?("Could not connect: \(error?.localizedDescription ?? "unknown")")
        peripheral = nil
        c.scanForPeripherals(withServices: [Self.hrService], options: nil)
    }

    func peripheral(_ p: CBPeripheral, didDiscoverServices error: Error?) {
        for s in p.services ?? [] where s.uuid == Self.hrService {
            p.discoverCharacteristics([Self.hrMeasurement], for: s)
        }
    }

    func peripheral(_ p: CBPeripheral, didDiscoverCharacteristicsFor s: CBService, error: Error?) {
        for ch in s.characteristics ?? [] where ch.uuid == Self.hrMeasurement {
            p.setNotifyValue(true, for: ch)
        }
    }

    func peripheral(_ p: CBPeripheral, didUpdateValueFor ch: CBCharacteristic, error: Error?) {
        guard let d = ch.value, d.count >= 2 else { return }
        let b = [UInt8](d)
        // Heart Rate Measurement: flags bit 0 = value is UInt16
        let bpm = (b[0] & 0x01) == 0 ? Int(b[1]) : (d.count >= 3 ? Int(b[1]) | (Int(b[2]) << 8) : 0)
        if bpm > 0 { onBPM?(bpm, "\(p.name ?? "heart-rate device") [\(p.identifier.uuidString.prefix(8))]") }
    }
}
