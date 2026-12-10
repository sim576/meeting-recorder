"""오디오 변환을 PyAV(ffmpeg 라이브러리 내장)로: 윈도우처럼 afconvert가 없는 곳에서 쓴다.

audio.py의 같은 이름 함수와 결과가 같다 (모노 16bit WAV, 모노 AAC m4a).
"""

from __future__ import annotations

import math
import wave
from pathlib import Path
from typing import Iterator

import numpy as np

_CHUNK_SEC = 10


def _av():
    import av  # 무거워서 쓸 때만 불러온다

    return av


def _resampled_s16(blocks: Iterator[np.ndarray], src_sr: int, dst_sr: int) -> Iterator[np.ndarray]:
    """int16 모노 블록들을 dst_sr로 바꿔 int16 블록으로 돌려준다."""
    av = _av()
    rs = av.AudioResampler(format="s16", layout="mono", rate=dst_sr)
    pts = 0
    for blk in blocks:
        if not len(blk):
            continue
        frame = av.AudioFrame.from_ndarray(np.ascontiguousarray(blk, dtype="<i2").reshape(1, -1), format="s16", layout="mono")
        frame.sample_rate = src_sr
        frame.pts = pts
        pts += len(blk)
        for out in rs.resample(frame):
            yield out.to_ndarray().reshape(-1)
    for out in rs.resample(None):
        yield out.to_ndarray().reshape(-1)


def _pcm_blocks(pcm: Path, samplerate: int, gains: np.ndarray | None = None) -> Iterator[np.ndarray]:
    data = np.memmap(pcm, dtype="<i2", mode="r") if pcm.stat().st_size else np.zeros(0, dtype="<i2")
    step = max(samplerate * _CHUNK_SEC, 1)
    for start in range(0, len(data), step):
        blk = np.asarray(data[start:start + step])
        if gains is not None:
            idx = np.minimum((np.arange(start, start + len(blk)) // samplerate), len(gains) - 1)
            blk = np.clip(blk.astype(np.float32) * gains[idx], -32768, 32767).astype("<i2")
        yield blk


def _write_wav(blocks: Iterator[np.ndarray], samplerate: int, out: Path) -> Path:
    tmp = out.with_name(out.stem + ".tmp.wav")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(samplerate)
        for blk in blocks:
            w.writeframes(np.asarray(blk, dtype="<i2").tobytes())
    tmp.replace(out)
    return out


def pcm_to_wav16k(pcm: Path, samplerate: int, out: Path) -> Path:
    return _write_wav(_resampled_s16(_pcm_blocks(pcm, samplerate), samplerate, 16000), 16000, out)


def _decode_s16(src: Path, rate: int | None = None) -> tuple[Iterator[np.ndarray], int]:
    """오디오 파일을 모노 int16 블록으로 디코딩한다. (블록들, 샘플레이트)"""
    av = _av()
    container = av.open(str(src))
    stream = container.streams.audio[0]
    sr = rate or stream.rate or 48000
    rs = av.AudioResampler(format="s16", layout="mono", rate=sr)

    def gen() -> Iterator[np.ndarray]:
        try:
            for frame in container.decode(stream):
                frame.pts = None
                for out in rs.resample(frame):
                    yield out.to_ndarray().reshape(-1)
            for out in rs.resample(None):
                yield out.to_ndarray().reshape(-1)
        finally:
            container.close()

    return gen(), sr


def to_wav16k(src: Path, out: Path) -> Path:
    """아무 오디오 파일(m4a 등) → 16kHz 모노 WAV."""
    blocks, _ = _decode_s16(src, 16000)
    return _write_wav(blocks, 16000, out)


def _encode_aac(blocks: Iterator[np.ndarray], samplerate: int, out: Path, bitrate_bps: int) -> Path:
    av = _av()
    tmp = out.with_name(out.stem + ".tmp.m4a")
    container = av.open(str(tmp), mode="w", format="mp4")
    try:
        stream = container.add_stream("aac", rate=samplerate)
        stream.layout = "mono"
        stream.bit_rate = bitrate_bps
        pts = 0
        for blk in blocks:
            if not len(blk):
                continue
            frame = av.AudioFrame.from_ndarray(np.ascontiguousarray(blk, dtype="<i2").reshape(1, -1), format="s16", layout="mono")
            frame.sample_rate = samplerate
            frame.pts = pts
            pts += len(blk)
            for packet in stream.encode(frame):
                container.mux(packet)
        for packet in stream.encode(None):
            container.mux(packet)
    finally:
        container.close()
    tmp.replace(out)
    return out


def pcm_to_m4a(pcm: Path, samplerate: int, out: Path, bitrate_bps: int, gains: np.ndarray | None) -> Path:
    return _encode_aac(_pcm_blocks(pcm, samplerate, gains), samplerate, out, bitrate_bps)


def duration_sec(path: Path) -> float:
    av = _av()
    with av.open(str(path)) as c:
        if c.duration:
            return float(c.duration / av.time_base)
        s = c.streams.audio[0]
        if s.duration and s.time_base:
            return float(s.duration * s.time_base)
    raise ValueError(f"길이를 알 수 없습니다: {path}")


def split_by_size(src: Path, max_bytes: int, out_dir: Path, stem: str) -> list[Path]:
    """audio.split_by_size와 같음: max_bytes를 넘으면 같은 길이로 나눠 다시 압축한다."""
    size = src.stat().st_size
    if size <= max_bytes:
        return [src]
    blocks, sr = _decode_s16(src)
    samples = np.concatenate(list(blocks)) if size else np.zeros(0, dtype="<i2")
    bps = max(int(size * 8 / max(len(samples) / sr, 1)), 16000)
    n = math.ceil(size / (max_bytes * 0.92))
    for _ in range(6):
        per = math.ceil(len(samples) / n)
        parts = []
        for i in range(n):
            p = out_dir / f"{stem}_{i + 1}of{n}.m4a"
            piece = samples[i * per:(i + 1) * per]
            _encode_aac(iter([piece[j:j + sr * _CHUNK_SEC] for j in range(0, len(piece), sr * _CHUNK_SEC)]), sr, p, bps)
            parts.append(p)
        if all(p.stat().st_size <= max_bytes for p in parts):
            return parts
        for p in parts:
            p.unlink(missing_ok=True)
        n += 1
    raise ValueError("오디오를 첨부 한도 이하로 나누지 못했습니다")
