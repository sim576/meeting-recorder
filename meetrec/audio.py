"""ffmpeg로 압축(모노 AAC m4a), Whisper용 16kHz WAV 변환, 용량 기준 분할."""

from __future__ import annotations

import json
import logging
import math
import shutil
import subprocess
from pathlib import Path

from . import proc

log = logging.getLogger(__name__)


class FFmpegError(Exception):
    pass


def _ffmpeg() -> str:
    b = shutil.which("ffmpeg")
    if not b:
        raise FFmpegError("ffmpeg를 찾을 수 없습니다 (brew install ffmpeg)")
    return b


def _run(args: list[str]) -> None:
    r = proc.run(args)  # 잠자기에 들어가면 멈출 수 있게
    if r.returncode != 0:
        raise FFmpegError(f"ffmpeg 실패: {' '.join(args[:6])}...\n{r.stderr[-1500:]}")


def _raw_input(pcm: Path, samplerate: int) -> list[str]:
    return ["-f", "s16le", "-ar", str(samplerate), "-ac", "1", "-i", str(pcm)]


def pcm_to_m4a(pcm: Path, samplerate: int, out: Path, bitrate: str = "32k", normalize: bool = True) -> Path:
    tmp = out.with_name(out.stem + ".tmp.m4a")
    args = [_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", *_raw_input(pcm, samplerate)]
    if normalize:
        # 발화자별 음량 차이를 줄인다 (원격 참석자 소리와 내 목소리 균형)
        args += ["-af", "dynaudnorm=f=250:g=15"]
    args += ["-ac", "1", "-c:a", "aac", "-b:a", bitrate, "-movflags", "+faststart", str(tmp)]
    _run(args)
    tmp.replace(out)
    return out


def pcm_to_wav16k(pcm: Path, samplerate: int, out: Path) -> Path:
    tmp = out.with_name(out.stem + ".tmp.wav")
    _run(
        [
            _ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
            *_raw_input(pcm, samplerate),
            "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(tmp),
        ]
    )
    tmp.replace(out)
    return out


def duration_sec(path: Path) -> float:
    probe = shutil.which("ffprobe")
    if not probe:
        raise FFmpegError("ffprobe를 찾을 수 없습니다")
    r = subprocess.run(
        [probe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True,
        text=True, encoding="utf-8", errors="replace",
    )
    if r.returncode != 0:
        raise FFmpegError(r.stderr)
    return float(json.loads(r.stdout)["format"]["duration"])


def split_by_size(src: Path, max_bytes: int, out_dir: Path, stem: str) -> list[Path]:
    """src가 max_bytes 이하면 그대로, 넘으면 시간 기준으로 같은 길이로 나눈다.

    AAC는 프레임 단위로 잘리므로 재인코딩 없이(-c copy) 자를 수 있다.
    """
    size = src.stat().st_size
    if size <= max_bytes:
        return [src]
    total = duration_sec(src)
    n = math.ceil(size / (max_bytes * 0.92))
    for _ in range(6):
        seg = total / n
        parts: list[Path] = []
        for i in range(n):
            p = out_dir / f"{stem}_{i + 1}of{n}.m4a"
            args = [_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{i * seg:.3f}", "-i", str(src)]
            if i < n - 1:
                args += ["-t", f"{seg:.3f}"]
            args += ["-c", "copy", "-movflags", "+faststart", str(p)]
            _run(args)
            parts.append(p)
        if all(p.stat().st_size <= max_bytes for p in parts):
            log.info("오디오 %d개로 분할 (%.1fMB)", n, size / 1e6)
            return parts
        for p in parts:
            p.unlink(missing_ok=True)
        n += 1
    raise FFmpegError("오디오를 첨부 한도 이하로 나누지 못했습니다")
