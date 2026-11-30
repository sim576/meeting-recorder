"""시스템 출력 기기 확인·변경.

meetrec-audiodev(CoreAudio 도우미)를 먼저 쓰고, 없으면 SwitchAudioSource(brew install switchaudio-osx)를 쓴다.
"""

from __future__ import annotations

import logging
import shutil
import subprocess

from meetrec import audiodev

log = logging.getLogger(__name__)


def _sas() -> str | None:
    return shutil.which("SwitchAudioSource")


def available() -> bool:
    return audiodev.available() or _sas() is not None


def current_output() -> str | None:
    if audiodev.available():
        try:
            return audiodev.current_output().get("name") or None
        except audiodev.AudioDevError as e:
            log.warning("현재 출력 기기 확인 실패: %s", e)
    b = _sas()
    if not b:
        return None
    r = subprocess.run([b, "-c", "-t", "output"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
    return (r.stdout.strip() or None) if r.returncode == 0 else None


def set_output(name: str) -> bool:
    if not name:
        return False
    if audiodev.available():
        try:
            audiodev.set_output(name)
            return True
        except audiodev.AudioDevError as e:
            log.warning("출력 기기 전환 실패(%s): %s", name, e)
    b = _sas()
    if not b:
        return False
    r = subprocess.run([b, "-s", name, "-t", "output"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
    ok = r.returncode == 0 and "could not" not in (r.stdout + r.stderr).lower()
    if not ok:
        log.warning("출력 기기 전환 실패(%s): %s %s", name, r.stdout.strip(), r.stderr.strip())
    return ok
