"""윈도우 녹음: 스피커로 나오는 소리(WASAPI 루프백, 화상회의 상대방) + 마이크(내 목소리)를 모노 PCM 하나로 섞어 기록한다.

- 마이크를 시계로 삼는다: 마이크 블록이 올 때마다 같은 길이의 스피커 소리를 꺼내 섞는다.
- WASAPI 루프백은 아무 소리도 나지 않을 때 데이터를 주지 않는다 → 모자라면 무음으로 채운다.
  (맥에서 대면 미팅이 무음으로 녹음됐던 문제처럼 스피커가 조용하다고 마이크까지 멈추지 않게)
- 스피커 소리는 조금(약 0.12초) 모았다가 꺼내서, 두 장치의 블록 타이밍이 어긋나도 끊기지 않게 한다.
- 출력 기기가 바뀌면(이어폰 연결 등) 새 기기로 다시 연결한다.

출력 형식은 맥(taprecorder)과 같다: 16bit 모노 PCM, 샘플레이트는 마이크 기준.
"""

from __future__ import annotations

import collections
import logging
import queue
import threading
import time
from pathlib import Path

import numpy as np

from .osutil import IS_WINDOWS

log = logging.getLogger(__name__)


class RecorderError(Exception):
    pass


# ---------------------------------------------------------------- 섞기 (플랫폼과 무관, 테스트 가능)
class LinearResampler:
    """블록 단위로 이어지는 선형 보간 리샘플러 (블록 경계에서 끊기지 않게 위치를 이어 간다)."""

    def __init__(self, src_sr: int, dst_sr: int):
        self.src_sr, self.dst_sr = int(src_sr), int(dst_sr)
        self.ratio = self.src_sr / self.dst_sr
        self._pos = 0.0  # 다음 출력 샘플의 원본 위치 (_tail 기준)
        self._tail = np.zeros(0, dtype=np.float32)

    def process(self, x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, dtype=np.float32)
        if self.src_sr == self.dst_sr:
            return x
        buf = np.concatenate([self._tail, x]) if len(self._tail) else x
        last = len(buf) - 1
        if last < self._pos:
            self._tail = buf
            return np.zeros(0, dtype=np.float32)
        n = int(np.floor((last - self._pos) / self.ratio)) + 1
        idx = self._pos + np.arange(n) * self.ratio
        out = np.interp(idx, np.arange(len(buf)), buf).astype(np.float32)
        nxt = self._pos + n * self.ratio
        drop = int(np.floor(nxt))
        self._tail = buf[drop:]
        self._pos = nxt - drop
        return out


def to_mono(data: bytes, channels: int) -> np.ndarray:
    """16bit 인터리브 PCM → float32 모노 (-1..1)."""
    x = np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        x = x[: len(x) - len(x) % channels].reshape(-1, channels).mean(axis=1)
    return x


class Mixer:
    """스피커 소리를 모아 두었다가 마이크 블록에 맞춰 섞는다."""

    def __init__(self, out_sr: int, sys_gain: float = 1.0, mic_gain: float = 1.0,
                 prefill_sec: float = 0.12, max_lag_sec: float = 0.6):
        self.out_sr = int(out_sr)
        self.sys_gain, self.mic_gain = float(sys_gain), float(mic_gain)
        self.prefill = int(prefill_sec * out_sr)
        self.max_lag = int(max_lag_sec * out_sr)
        self._lock = threading.Lock()
        self._buf: collections.deque[np.ndarray] = collections.deque()
        self._buffered = 0
        self._primed = False
        self._sys_rs: LinearResampler | None = None
        self._mic_rs: LinearResampler | None = None
        self.sys_peak = 0.0
        self.mic_peak = 0.0
        self.sys_now = 0.0   # 최근 블록 소리 크기 (콘솔 막대용)
        self.mic_now = 0.0
        self.trimmed = 0     # 밀려서 버린 스피커 샘플 수 (시계 차이)

    def reset_system(self) -> None:
        with self._lock:
            self._buf.clear()
            self._buffered = 0
            self._primed = False
            self._sys_rs = None

    def push_system(self, mono: np.ndarray, sr: int) -> None:
        if self._sys_rs is None or self._sys_rs.src_sr != int(sr):
            self._sys_rs = LinearResampler(sr, self.out_sr)
        x = self._sys_rs.process(mono)
        if not len(x):
            return
        with self._lock:
            self._buf.append(x)
            self._buffered += len(x)
            if self._buffered > self.max_lag:  # 스피커 쪽 시계가 더 빠름: 오래된 것을 버리고 지연을 다시 줄인다
                drop = self._buffered - self.prefill
                self.trimmed += drop
                while drop > 0 and self._buf:
                    head = self._buf[0]
                    if len(head) <= drop:
                        self._buf.popleft()
                        drop -= len(head)
                        self._buffered -= len(head)
                    else:
                        self._buf[0] = head[drop:]
                        self._buffered -= drop
                        drop = 0

    def _take(self, n: int) -> np.ndarray:
        out = np.zeros(n, dtype=np.float32)
        with self._lock:
            if not self._primed:
                if self._buffered < self.prefill:
                    return out
                self._primed = True
            filled = 0
            while filled < n and self._buf:
                head = self._buf[0]
                k = min(len(head), n - filled)
                out[filled:filled + k] = head[:k]
                if k == len(head):
                    self._buf.popleft()
                else:
                    self._buf[0] = head[k:]
                filled += k
                self._buffered -= k
            if filled < n:  # 스피커 소리가 멈춤: 다음엔 다시 조금 모았다가 꺼낸다
                self._primed = False
        return out

    def mix(self, mic: np.ndarray, mic_sr: int | None = None) -> np.ndarray:
        """마이크 블록(float32 모노)에 같은 길이의 스피커 소리를 섞어 int16으로 돌려준다."""
        if mic_sr and int(mic_sr) != self.out_sr:
            if self._mic_rs is None or self._mic_rs.src_sr != int(mic_sr):
                self._mic_rs = LinearResampler(mic_sr, self.out_sr)
            mic = self._mic_rs.process(mic)
        mic = np.asarray(mic, dtype=np.float32)
        sys_ = self._take(len(mic))
        if len(mic):
            mp, sp = float(np.max(np.abs(mic))), float(np.max(np.abs(sys_)))
            self.mic_now, self.sys_now = mp, sp
            self.mic_peak = max(self.mic_peak, mp)
            self.sys_peak = max(self.sys_peak, sp)
        y = mic * self.mic_gain + sys_ * self.sys_gain
        return (np.clip(y, -1.0, 1.0) * 32767).astype("<i2")


# ---------------------------------------------------------------- 윈도우 장치
def default_output_id() -> str | None:
    """지금 기본 출력 기기(스피커·이어폰)의 ID. 바뀌었는지 비교용 (Core Audio COM, ctypes)."""
    if not IS_WINDOWS:
        return None
    import ctypes
    from ctypes import POINTER, WINFUNCTYPE, byref, c_int, c_long, c_ulong, c_void_p

    ole32 = ctypes.windll.ole32

    class GUID(ctypes.Structure):
        _fields_ = [("d1", c_ulong), ("d2", ctypes.c_ushort), ("d3", ctypes.c_ushort), ("d4", ctypes.c_ubyte * 8)]

    def guid(s: str) -> GUID:
        g = GUID()
        ole32.CLSIDFromString(ctypes.c_wchar_p(s), byref(g))
        return g

    def vt(obj: c_void_p):
        return ctypes.cast(obj.value, POINTER(POINTER(c_void_p)))[0]

    init = ole32.CoInitializeEx(None, 0x2)  # 이 스레드에서 COM 사용 (이미 초기화됐으면 1 또는 다른 모드 오류)
    enum, dev, pid = c_void_p(), c_void_p(), c_void_p()
    try:
        clsid = guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")  # MMDeviceEnumerator
        iid = guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")    # IMMDeviceEnumerator
        if ole32.CoCreateInstance(byref(clsid), None, 0x17, byref(iid), byref(enum)) != 0 or not enum.value:
            return None
        get_default = WINFUNCTYPE(c_long, c_void_p, c_int, c_int, POINTER(c_void_p))(vt(enum)[4])
        if get_default(enum, 0, 0, byref(dev)) != 0 or not dev.value:  # eRender, eConsole
            return None
        get_id = WINFUNCTYPE(c_long, c_void_p, POINTER(c_void_p))(vt(dev)[5])
        if get_id(dev, byref(pid)) != 0 or not pid.value:
            return None
        return ctypes.wstring_at(pid.value)
    except Exception:
        log.debug("기본 출력 기기 확인 실패", exc_info=True)
        return None
    finally:
        if pid.value:
            ole32.CoTaskMemFree(pid)
        for obj in (dev, enum):
            if obj.value:
                WINFUNCTYPE(c_ulong, c_void_p)(vt(obj)[2])(obj)
        if init in (0, 1):
            ole32.CoUninitialize()


def _pa():
    import pyaudiowpatch as pyaudio  # 윈도우 전용 (PortAudio + WASAPI 루프백)

    return pyaudio


def _wasapi_inputs(p, api_index: int) -> list[dict]:
    out = []
    for i in range(p.get_device_count()):
        d = p.get_device_info_by_index(i)
        if d.get("hostApi") == api_index and d.get("maxInputChannels", 0) > 0 and not d.get("isLoopbackDevice"):
            out.append(d)
    return out


def list_devices() -> list[dict]:
    """콘솔에 보여 줄 마이크 목록. devices.py 형식 (uid=기기 이름, 기본 마이크는 transport='bltn')."""
    if not IS_WINDOWS:
        return []
    pyaudio = _pa()
    p = pyaudio.PyAudio()
    try:
        api = p.get_host_api_info_by_type(pyaudio.paWASAPI)
        default = api.get("defaultInputDevice", -1)
        devices = []
        for d in _wasapi_inputs(p, api["index"]):
            devices.append({
                "uid": d["name"], "name": d["name"], "inputs": int(d["maxInputChannels"]), "outputs": 0,
                "transport": "bltn" if d["index"] == default else "wasapi",
            })
        return devices
    finally:
        p.terminate()


# ---------------------------------------------------------------- 녹음기
class WasapiRecorder:
    """app.py의 TapRecorder와 같은 모양 (start/stop/elapsed/levels/stalled_for/restart_stream)."""

    def __init__(self, out_path: Path, mic_name: str = "", mix_cfg: dict | None = None):
        self.out_path = Path(out_path)
        self.mic_name = mic_name
        self.mix_cfg = mix_cfg or {}
        self.samplerate = 48000
        self.channels = 2
        self.overflows = 0
        self.restarts = 0
        self.restarts_without_audio = 0
        self.got_audio = False
        self.mic_used = ""
        self.output_used = ""
        self._sys_idx = [0]   # audio_check 표시용 (스피커 소리를 녹음하는지)
        self._mic_idx = [1]
        self.mixer: Mixer | None = None
        self.started_at: float | None = None
        self._p = None
        self._mic_stream = None
        self._loop_stream = None
        self._q: queue.Queue = queue.Queue()
        self._writer: threading.Thread | None = None
        self._frames = 0
        self._last_mic = time.monotonic()
        self._output_id: str | None = None
        self._lock = threading.RLock()

    # -- 상태
    @property
    def elapsed(self) -> float:
        return time.time() - self.started_at if self.started_at else 0.0

    @property
    def system_peak(self) -> float:
        return self.mixer.sys_peak if self.mixer else 0.0

    @property
    def mic_peak(self) -> float:
        return self.mixer.mic_peak if self.mixer else 0.0

    @property
    def stalled_for(self) -> float:
        return time.monotonic() - self._last_mic

    def levels(self) -> tuple[float, float]:
        if not self.mixer or self.stalled_for > 1.5:
            return 0.0, 0.0
        return self.mixer.sys_now, self.mixer.mic_now

    # -- 열기·닫기
    def _find_mic(self, p, api: dict) -> dict:
        mics = _wasapi_inputs(p, api["index"])
        if not mics:
            raise RecorderError("마이크를 찾지 못했어요. 마이크가 연결돼 있는지 확인해 주세요.")
        if self.mic_name:
            found = next((d for d in mics if d["name"] == self.mic_name), None)
            if found:
                return found
            log.warning("고른 마이크(%s)가 없어 기본 마이크를 씀", self.mic_name)
        return next((d for d in mics if d["index"] == api.get("defaultInputDevice")), mics[0])

    def _open(self, first: bool) -> None:
        pyaudio = _pa()
        p = pyaudio.PyAudio()
        try:
            api = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            mic = self._find_mic(p, api)
            mic_sr, mic_ch = int(mic["defaultSampleRate"]), int(mic["maxInputChannels"])
            if first:
                self.samplerate = mic_sr
                self.mixer = Mixer(mic_sr, self.mix_cfg.get("system_gain", 1.0), self.mix_cfg.get("mic_gain", 1.0))
            mixer = self.mixer

            def on_mic(in_data, frame_count, time_info, status):
                if status:
                    self.overflows += 1
                self._q.put(mixer.mix(to_mono(in_data, mic_ch), mic_sr).tobytes())
                self._last_mic = time.monotonic()
                return (None, pyaudio.paContinue)

            mic_stream = p.open(format=pyaudio.paInt16, channels=mic_ch, rate=mic_sr, input=True,
                                input_device_index=mic["index"], frames_per_buffer=max(mic_sr // 50, 256),
                                stream_callback=on_mic)
            loop_stream, out_name = None, ""
            try:
                loop = p.get_default_wasapi_loopback()
                l_sr, l_ch = int(loop["defaultSampleRate"]), int(loop["maxInputChannels"])

                def on_loop(in_data, frame_count, time_info, status):
                    mixer.push_system(to_mono(in_data, l_ch), l_sr)
                    return (None, pyaudio.paContinue)

                loop_stream = p.open(format=pyaudio.paInt16, channels=l_ch, rate=l_sr, input=True,
                                     input_device_index=loop["index"], frames_per_buffer=max(l_sr // 50, 256),
                                     stream_callback=on_loop)
                out_name = loop["name"].replace(" [Loopback]", "")
            except Exception as e:  # 스피커가 없는 경우 등: 마이크만 녹음
                log.warning("스피커 소리(루프백)를 열지 못해 마이크만 녹음: %s", e)
            mixer.reset_system()
            mic_stream.start_stream()
            if loop_stream is not None:
                loop_stream.start_stream()
        except Exception:
            p.terminate()
            raise
        self._p, self._mic_stream, self._loop_stream = p, mic_stream, loop_stream
        self.mic_used, self.output_used = mic["name"], out_name
        self._sys_idx = [0] if loop_stream is not None else []
        self._output_id = default_output_id()
        self._last_mic = time.monotonic()
        log.info("녹음 장치: 마이크 %s (%dHz, %dch), 스피커 %s", mic["name"], mic_sr, mic_ch, out_name or "-")

    def _close(self) -> None:
        for s in (self._mic_stream, self._loop_stream):
            if s is None:
                continue
            try:
                s.stop_stream()
                s.close()
            except Exception:
                log.debug("스트림 닫기 실패", exc_info=True)
        self._mic_stream = self._loop_stream = None
        if self._p is not None:
            try:
                self._p.terminate()
            except Exception:
                log.debug("PortAudio 종료 실패", exc_info=True)
            self._p = None

    def _write_loop(self, f) -> None:
        while True:
            data = self._q.get()
            if data is None:
                break
            f.write(data)
            n = len(data) // 2
            if n:
                self._frames += n
                self.got_audio = True
                self.restarts_without_audio = 0

    # -- 녹음
    def start(self) -> None:
        self.out_path.parent.mkdir(parents=True, exist_ok=True)
        f = open(self.out_path, "ab")
        try:
            with self._lock:
                self._open(first=True)
        except Exception as e:
            f.close()
            raise RecorderError(str(e)) from e
        self._writer = threading.Thread(target=self._write_loop, args=(f,), name="wasapi-writer", daemon=True)
        self._writer.start()
        self._file = f
        self.started_at = time.time()

    def output_changed(self) -> bool:
        """기본 출력 기기가 녹음을 시작할 때와 달라졌는지 (이어폰을 꽂은 경우 등)."""
        cur = default_output_id()
        return bool(cur and self._output_id and cur != self._output_id)

    def restart_stream(self) -> bool:
        """장치를 다시 연다 (끊김·출력 기기 변경). 끊긴 동안은 무음으로 채워 녹음 시간과 맞춘다."""
        with self._lock:
            gap = min(self.stalled_for, 60.0)
            self._close()
            if gap > 0.5:
                self._q.put(np.zeros(int(gap * self.samplerate), dtype="<i2").tobytes())
            try:
                self._open(first=False)
            except Exception as e:
                log.warning("녹음 장치를 다시 열지 못함: %s", e)
                return False
            self.restarts += 1
            self.restarts_without_audio += 1
            return True

    def stop(self) -> float:
        with self._lock:
            self._close()
        self._q.put(None)
        if self._writer is not None:
            self._writer.join(timeout=10)
        f = getattr(self, "_file", None)
        if f is not None:
            f.close()
        return self._frames / float(self.samplerate)
