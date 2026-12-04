// meetrec-audiodev: 미팅 녹취 앱이 쓰는 CoreAudio 도우미.
//
// 오디오 MIDI 설정에서 손으로 하던 일을 대신한다.
//   list                                            모든 오디오 기기 (JSON)
//   current-output                                  현재 출력 기기 (통합/다중 기기면 주 기기 포함)
//   set-output --device <이름 또는 UID>              시스템 출력 기기 변경
//   current-input / set-input --device X             시스템 기본 입력(마이크) 확인·변경
//   remove --name N --uid U                          통합/다중 기기 지우기 (녹음이 끝나면 정리)
//   volume --device X [--set 0.0~1.0]                출력 기기 볼륨 확인·변경 (다중 출력 기기로 녹음 중일 때 쓰는 용도)
//   mic-users                                        지금 마이크를 쓰고 있는 앱(프로세스) 목록 — 화상회의 중인지 판단용 (macOS 14+)
//   ensure-input  --name N --uid U [--mic 이름] [--recreate]
//       BlackHole(채널 1,2) + 마이크(채널 3…) 통합 기기를 없으면 만들고, 구성이 다르면 다시 만든다.
//   prepare-output --name N --uid U [--main 이름] [--activate]
//       '현재 출력 기기 + BlackHole' 다중 출력 기기를 맞춰 둔다. (에어팟을 쓰면 에어팟 + BlackHole)
//       --activate 를 주면 시스템 출력을 그 기기로 바꾼다.
//
// 결과는 항상 stdout에 JSON 한 줄. 실패하면 {"error": "...", "code": "..."} 와 종료 코드 1.
//
// 빌드: swiftc -O tools/audiodev.swift -o ~/.meeting-recorder/bin/meetrec-audiodev  (install.sh가 해 줌)

import CoreAudio
import Foundation

struct Fail: Error {
    let message: String
    let code: String
    init(_ message: String, code: String = "failed") {
        self.message = message
        self.code = code
    }
}

struct Device {
    let id: AudioObjectID
    let uid: String
    let name: String
    let inputs: Int
    let outputs: Int
    let transport: UInt32

    var isBlackHole: Bool { uid.hasPrefix("BlackHole") || name.localizedCaseInsensitiveContains("BlackHole") }
    var isAggregate: Bool { transport == kAudioDeviceTransportTypeAggregate }
    var isBuiltIn: Bool { transport == kAudioDeviceTransportTypeBuiltIn }

    var json: [String: Any] {
        ["id": Int(id), "uid": uid, "name": name, "inputs": inputs, "outputs": outputs,
         "transport": fourCC(transport), "aggregate": isAggregate]
    }
}

func fourCC(_ v: UInt32) -> String {
    let bytes = [24, 16, 8, 0].map { UInt8((v >> UInt32($0)) & 0xFF) }
    return String(bytes: bytes, encoding: .ascii)?.trimmingCharacters(in: .whitespaces) ?? String(v)
}

// MARK: - CoreAudio 속성 읽기/쓰기

let systemObject = AudioObjectID(kAudioObjectSystemObject)

func address(_ selector: AudioObjectPropertySelector,
             _ scope: AudioObjectPropertyScope = kAudioObjectPropertyScopeGlobal) -> AudioObjectPropertyAddress {
    AudioObjectPropertyAddress(mSelector: selector, mScope: scope, mElement: kAudioObjectPropertyElementMain)
}

func getString(_ id: AudioObjectID, _ selector: AudioObjectPropertySelector) -> String? {
    var addr = address(selector)
    var value: Unmanaged<CFString>?
    var size = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
    let status = withUnsafeMutablePointer(to: &value) { AudioObjectGetPropertyData(id, &addr, 0, nil, &size, $0) }
    guard status == noErr, let v = value else { return nil }
    return v.takeRetainedValue() as String
}

func getStringArray(_ id: AudioObjectID, _ selector: AudioObjectPropertySelector) -> [String] {
    var addr = address(selector)
    var value: Unmanaged<CFArray>?
    var size = UInt32(MemoryLayout<Unmanaged<CFArray>?>.size)
    let status = withUnsafeMutablePointer(to: &value) { AudioObjectGetPropertyData(id, &addr, 0, nil, &size, $0) }
    guard status == noErr, let v = value else { return [] }
    return (v.takeRetainedValue() as NSArray) as? [String] ?? []
}

func getUInt32(_ id: AudioObjectID, _ selector: AudioObjectPropertySelector) -> UInt32 {
    var addr = address(selector)
    var value: UInt32 = 0
    var size = UInt32(MemoryLayout<UInt32>.size)
    _ = AudioObjectGetPropertyData(id, &addr, 0, nil, &size, &value)
    return value
}

func channelCount(_ id: AudioObjectID, _ scope: AudioObjectPropertyScope) -> Int {
    var addr = address(kAudioDevicePropertyStreamConfiguration, scope)
    var size: UInt32 = 0
    guard AudioObjectGetPropertyDataSize(id, &addr, 0, nil, &size) == noErr, size > 0 else { return 0 }
    let raw = UnsafeMutableRawPointer.allocate(byteCount: Int(size), alignment: MemoryLayout<AudioBufferList>.alignment)
    defer { raw.deallocate() }
    guard AudioObjectGetPropertyData(id, &addr, 0, nil, &size, raw) == noErr else { return 0 }
    let list = UnsafeMutableAudioBufferListPointer(raw.assumingMemoryBound(to: AudioBufferList.self))
    return list.reduce(0) { $0 + Int($1.mNumberChannels) }
}

func device(_ id: AudioObjectID) -> Device {
    Device(id: id,
           uid: getString(id, kAudioDevicePropertyDeviceUID) ?? "",
           name: getString(id, kAudioObjectPropertyName) ?? "",
           inputs: channelCount(id, kAudioObjectPropertyScopeInput),
           outputs: channelCount(id, kAudioObjectPropertyScopeOutput),
           transport: getUInt32(id, kAudioDevicePropertyTransportType))
}

func allDevices() -> [Device] {
    var addr = address(kAudioHardwarePropertyDevices)
    var size: UInt32 = 0
    guard AudioObjectGetPropertyDataSize(systemObject, &addr, 0, nil, &size) == noErr else { return [] }
    var ids = [AudioObjectID](repeating: 0, count: Int(size) / MemoryLayout<AudioObjectID>.size)
    guard AudioObjectGetPropertyData(systemObject, &addr, 0, nil, &size, &ids) == noErr else { return [] }
    return ids.map(device)
}

func defaultOutputID() -> AudioObjectID {
    var addr = address(kAudioHardwarePropertyDefaultOutputDevice)
    var id: AudioObjectID = 0
    var size = UInt32(MemoryLayout<AudioObjectID>.size)
    _ = AudioObjectGetPropertyData(systemObject, &addr, 0, nil, &size, &id)
    return id
}

func defaultInputID() -> AudioObjectID {
    var addr = address(kAudioHardwarePropertyDefaultInputDevice)
    var id: AudioObjectID = 0
    var size = UInt32(MemoryLayout<AudioObjectID>.size)
    _ = AudioObjectGetPropertyData(systemObject, &addr, 0, nil, &size, &id)
    return id
}

func setDefaultInput(_ id: AudioObjectID) throws {
    var addr = address(kAudioHardwarePropertyDefaultInputDevice)
    var value = id
    let status = AudioObjectSetPropertyData(systemObject, &addr, 0, nil, UInt32(MemoryLayout<AudioObjectID>.size), &value)
    if status != noErr { throw Fail("입력 기기를 바꾸지 못했습니다 (OSStatus \(status))") }
}

/// 출력 볼륨(0~1). 기기 전체(element 0)를 먼저, 안 되면 채널 1·2를 쓴다.
func outputVolume(_ id: AudioObjectID) -> Float32? {
    for element: UInt32 in [0, 1, 2] {
        var addr = AudioObjectPropertyAddress(mSelector: kAudioDevicePropertyVolumeScalar,
                                              mScope: kAudioObjectPropertyScopeOutput, mElement: element)
        guard AudioObjectHasProperty(id, &addr) else { continue }
        var v: Float32 = 0
        var size = UInt32(MemoryLayout<Float32>.size)
        if AudioObjectGetPropertyData(id, &addr, 0, nil, &size, &v) == noErr { return v }
    }
    return nil
}

func setOutputVolume(_ id: AudioObjectID, _ value: Float32) -> Bool {
    var ok = false
    for element: UInt32 in [0, 1, 2] {
        var addr = AudioObjectPropertyAddress(mSelector: kAudioDevicePropertyVolumeScalar,
                                              mScope: kAudioObjectPropertyScopeOutput, mElement: element)
        guard AudioObjectHasProperty(id, &addr) else { continue }
        var settable: DarwinBoolean = false
        guard AudioObjectIsPropertySettable(id, &addr, &settable) == noErr, settable.boolValue else { continue }
        var v = max(0, min(1, value))
        if AudioObjectSetPropertyData(id, &addr, 0, nil, UInt32(MemoryLayout<Float32>.size), &v) == noErr {
            ok = true
            if element == 0 { break }  // 기기 전체 볼륨을 바꿨으면 채널별은 건너뜀
        }
    }
    return ok
}

/// 마이크(입력)를 쓰고 있는 프로세스: [{pid, bundle}] (macOS 14+의 CoreAudio 프로세스 객체)
func micUsers() -> [[String: Any]]? {
    guard #available(macOS 14.0, *) else { return nil }
    var addr = address(kAudioHardwarePropertyProcessObjectList)
    var size: UInt32 = 0
    guard AudioObjectGetPropertyDataSize(systemObject, &addr, 0, nil, &size) == noErr else { return nil }
    var ids = [AudioObjectID](repeating: 0, count: Int(size) / MemoryLayout<AudioObjectID>.size)
    guard AudioObjectGetPropertyData(systemObject, &addr, 0, nil, &size, &ids) == noErr else { return nil }
    var out: [[String: Any]] = []
    for id in ids where getUInt32(id, kAudioProcessPropertyIsRunningInput) != 0 {
        var pidAddr = address(kAudioProcessPropertyPID)
        var pid: pid_t = 0
        var psize = UInt32(MemoryLayout<pid_t>.size)
        _ = AudioObjectGetPropertyData(id, &pidAddr, 0, nil, &psize, &pid)
        out.append(["pid": Int(pid), "bundle": getString(id, kAudioProcessPropertyBundleID) ?? ""])
    }
    return out
}

func setDefaultOutput(_ id: AudioObjectID) throws {
    var addr = address(kAudioHardwarePropertyDefaultOutputDevice)
    var value = id
    let status = AudioObjectSetPropertyData(systemObject, &addr, 0, nil, UInt32(MemoryLayout<AudioObjectID>.size), &value)
    if status != noErr { throw Fail("출력 기기를 바꾸지 못했습니다 (OSStatus \(status))") }
}

func subdeviceUIDs(_ d: Device) -> [String] { getStringArray(d.id, kAudioAggregateDevicePropertyFullSubDeviceList) }
func mainSubdeviceUID(_ d: Device) -> String? { getString(d.id, kAudioAggregateDevicePropertyMainSubDevice) }

// MARK: - 기기 찾기

func norm(_ s: String) -> String { s.precomposedStringWithCanonicalMapping.lowercased() }

/// 이름(정확히 → 포함) 또는 UID로 찾는다.
func find(_ key: String, in devices: [Device], where ok: (Device) -> Bool) -> Device? {
    let k = norm(key)
    let pool = devices.filter(ok)
    return pool.first { $0.uid == key } ?? pool.first { norm($0.name) == k } ?? pool.first { norm($0.name).contains(k) }
}

func blackHole(_ devices: [Device], input: Bool) throws -> Device {
    let candidates = devices.filter { $0.isBlackHole && !$0.isAggregate && (input ? $0.inputs > 0 : $0.outputs > 0) }
    // 2ch를 우선 (16ch 등도 설치돼 있을 수 있음)
    if let d = candidates.first(where: { $0.uid.hasPrefix("BlackHole2ch") }) ?? candidates.first { return d }
    throw Fail("BlackHole이 설치돼 있지 않습니다. 터미널에서 'brew install blackhole-2ch'를 실행해 주세요.", code: "no_blackhole")
}

/// 녹음에 쓸 마이크: 지정한 이름 → 내장 마이크 → 현재 기본 입력 기기
func pickMic(_ name: String?, _ devices: [Device]) throws -> Device {
    let usable: (Device) -> Bool = { $0.inputs > 0 && !$0.isBlackHole && !$0.isAggregate }
    if let n = name, !n.isEmpty {
        if let d = find(n, in: devices, where: usable) { return d }
        throw Fail("마이크 '\(n)'를 찾을 수 없습니다.", code: "no_mic")
    }
    if let d = devices.first(where: { usable($0) && $0.isBuiltIn }) { return d }
    var addr = address(kAudioHardwarePropertyDefaultInputDevice)
    var id: AudioObjectID = 0
    var size = UInt32(MemoryLayout<AudioObjectID>.size)
    _ = AudioObjectGetPropertyData(systemObject, &addr, 0, nil, &size, &id)
    if let d = devices.first(where: { $0.id == id && usable($0) }) { return d }
    throw Fail("사용할 마이크를 찾지 못했습니다.", code: "no_mic")
}

/// 다중 출력 기기의 '듣는' 쪽: 지정한 기기 → 현재 출력 기기(통합/다중 기기면 그 주 기기) → 내장 출력
func pickMainOutput(_ name: String?, _ devices: [Device], selfName: String, selfUID: String) throws -> Device {
    let usable: (Device) -> Bool = { $0.outputs > 0 && !$0.isBlackHole && !$0.isAggregate }
    if let n = name, !n.isEmpty {
        if let d = find(n, in: devices, where: usable) { return d }
        throw Fail("출력 기기 '\(n)'를 찾을 수 없습니다.", code: "no_output")
    }
    let current = defaultOutputID()
    if let d = devices.first(where: { $0.id == current }) {
        if usable(d) { return d }
        if d.isAggregate, let mu = mainSubdeviceUID(d), let m = devices.first(where: { $0.uid == mu && usable($0) }) {
            return m
        }
    }
    let builtIn = devices.filter { usable($0) && $0.isBuiltIn }
    // 이어폰이 꽂혀 있으면 이어폰, 아니면 스피커
    if let d = builtIn.first(where: { $0.uid.localizedCaseInsensitiveContains("Headphone") }) ?? builtIn.first { return d }
    throw Fail("소리를 낼 출력 기기를 찾지 못했습니다.", code: "no_output")
}

func existingAggregate(name: String, uid: String, _ devices: [Device]) -> Device? {
    devices.first { $0.uid == uid } ?? devices.first { $0.isAggregate && norm($0.name) == norm(name) }
}

// MARK: - 통합/다중 출력 기기 만들기

func destroy(_ d: Device) throws {
    let status = AudioHardwareDestroyAggregateDevice(d.id)
    if status != noErr { throw Fail("기존 기기 '\(d.name)'를 지우지 못했습니다 (OSStatus \(status))") }
}

func createAggregate(name: String, uid: String, stacked: Bool, subs: [(uid: String, drift: Bool)], main: String) throws -> Device {
    let description: [String: Any] = [
        "name": name,          // kAudioAggregateDeviceNameKey
        "uid": uid,            // kAudioAggregateDeviceUIDKey
        "private": 0,          // 다른 앱(녹음 앱, 회의 앱)에도 보이도록
        "stacked": stacked ? 1 : 0,  // 1이면 '다중 출력 기기'
        "master": main,        // kAudioAggregateDeviceMainSubDeviceKey
        "clock": main,         // kAudioAggregateDeviceClockDeviceKey
        "subdevices": subs.map { ["uid": $0.uid, "drift": $0.drift ? 1 : 0] },
    ]
    var newID: AudioObjectID = 0
    let status = AudioHardwareCreateAggregateDevice(description as CFDictionary, &newID)
    guard status == noErr, newID != 0 else { throw Fail("'\(name)' 기기를 만들지 못했습니다 (OSStatus \(status))") }
    // 하위 기기 구성이 끝나 채널이 잡힐 때까지 잠깐 기다린다.
    var d = device(newID)
    for _ in 0..<40 where (stacked ? d.outputs : d.inputs) == 0 {
        CFRunLoopRunInMode(.defaultMode, 0.05, false)
        d = device(newID)
    }
    return d
}

// MARK: - 명령

var args = Array(CommandLine.arguments.dropFirst())

func option(_ flag: String) -> String? {
    guard let i = args.firstIndex(of: flag), i + 1 < args.count else { return nil }
    return args[i + 1]
}

func required(_ flag: String) throws -> String {
    guard let v = option(flag), !v.isEmpty else { throw Fail("\(flag) 값이 필요합니다.", code: "usage") }
    return v
}

func emit(_ obj: Any) {
    let data = (try? JSONSerialization.data(withJSONObject: obj, options: [.sortedKeys])) ?? Data("{}".utf8)
    FileHandle.standardOutput.write(data)
    FileHandle.standardOutput.write(Data("\n".utf8))
}

func run() throws -> Any {
    let command = args.first ?? "help"
    switch command {
    case "list":
        return allDevices().map(\.json)

    case "current-output":
        let devices = allDevices()
        guard let d = devices.first(where: { $0.id == defaultOutputID() }) else { throw Fail("현재 출력 기기를 알 수 없습니다.") }
        var out = d.json
        if d.isAggregate, let mu = mainSubdeviceUID(d), let m = devices.first(where: { $0.uid == mu }) {
            out["main_uid"] = m.uid
            out["main_name"] = m.name
        }
        return out

    case "set-output":
        let key = try required("--device")
        guard let d = find(key, in: allDevices(), where: { $0.outputs > 0 }) else {
            throw Fail("출력 기기 '\(key)'를 찾을 수 없습니다.", code: "no_output")
        }
        try setDefaultOutput(d.id)
        return d.json

    case "current-input":
        guard let d = allDevices().first(where: { $0.id == defaultInputID() }) else { throw Fail("현재 입력 기기를 알 수 없습니다.") }
        return d.json

    case "set-input":
        let key = try required("--device")
        guard let d = find(key, in: allDevices(), where: { $0.inputs > 0 }) else {
            throw Fail("입력 기기 '\(key)'를 찾을 수 없습니다.", code: "no_input")
        }
        try setDefaultInput(d.id)
        return d.json

    case "remove":
        let name = try required("--name"), uid = try required("--uid")
        guard let d = existingAggregate(name: name, uid: uid, allDevices()) else { return ["removed": false] }
        try destroy(d)
        return ["removed": true]

    case "mic-users":
        guard let users = micUsers() else { throw Fail("이 macOS에서는 마이크 사용 앱을 확인할 수 없습니다.", code: "unsupported") }
        return users

    case "volume":
        let key = try required("--device")
        guard let d = find(key, in: allDevices(), where: { $0.outputs > 0 }) else {
            throw Fail("출력 기기 '\(key)'를 찾을 수 없습니다.", code: "no_output")
        }
        if let v = option("--set"), let f = Float32(v) {
            if !setOutputVolume(d.id, f) { throw Fail("'\(d.name)'의 볼륨은 바꿀 수 없습니다.", code: "no_volume") }
        }
        if let v = outputVolume(d.id) { return ["device": d.name, "volume": Double(v)] }
        return ["device": d.name, "volume": NSNull()]

    case "ensure-input":
        let name = try required("--name"), uid = try required("--uid")
        let devices = allDevices()
        let bh = try blackHole(devices, input: true)
        let mic = try pickMic(option("--mic"), devices)
        let wanted = [bh.uid, mic.uid]
        var result: [String: Any] = [
            "blackhole": bh.name, "mic": mic.name,
            "system_channels": Array(1...max(bh.inputs, 1)),
            "mic_channels": Array((bh.inputs + 1)...(bh.inputs + max(mic.inputs, 1))),
        ]
        if let existing = existingAggregate(name: name, uid: uid, devices),
           !args.contains("--recreate"), subdeviceUIDs(existing) == wanted {
            result["created"] = false
            result["device"] = existing.json
            return result
        }
        if let existing = existingAggregate(name: name, uid: uid, devices) { try destroy(existing) }
        let d = try createAggregate(name: name, uid: uid, stacked: false,
                                    subs: [(bh.uid, true), (mic.uid, false)], main: mic.uid)
        result["created"] = true
        result["device"] = d.json
        return result

    case "prepare-output":
        let name = try required("--name"), uid = try required("--uid")
        let devices = allDevices()
        let bh = try blackHole(devices, input: false)
        let main = try pickMainOutput(option("--main"), devices, selfName: name, selfUID: uid)
        let wanted = [main.uid, bh.uid]
        var d: Device
        var created = false
        if let existing = existingAggregate(name: name, uid: uid, devices),
           subdeviceUIDs(existing) == wanted, mainSubdeviceUID(existing) == main.uid {
            d = existing
        } else {
            if let existing = existingAggregate(name: name, uid: uid, devices) { try destroy(existing) }
            d = try createAggregate(name: name, uid: uid, stacked: true,
                                    subs: [(main.uid, false), (bh.uid, true)], main: main.uid)
            created = true
        }
        if args.contains("--activate") { try setDefaultOutput(d.id) }
        return ["created": created, "device": d.json, "main_name": main.name, "main_uid": main.uid,
                "activated": args.contains("--activate")]

    default:
        throw Fail("사용법: meetrec-audiodev list | current-output | set-output --device X | "
                   + "ensure-input --name N --uid U [--mic M] [--recreate] | "
                   + "prepare-output --name N --uid U [--main M] [--activate]", code: "usage")
    }
}

do {
    emit(try run())
} catch let f as Fail {
    emit(["error": f.message, "code": f.code])
    exit(1)
} catch {
    emit(["error": "\(error)", "code": "failed"])
    exit(1)
}
