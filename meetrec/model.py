"""받아쓰기 모델(Whisper, 약 1.6GB)을 처음 실행할 때 미리 내려받는다. 콘솔에 진행률을 보여 준다."""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

log = logging.getLogger(__name__)

APPROX_BYTES = 1_620_000_000  # whisper-large-v3-turbo (진행률 계산용 대략값)


def _cache_dir(repo: str) -> Path:
    try:
        from huggingface_hub.constants import HF_HUB_CACHE

        base = Path(HF_HUB_CACHE)
    except Exception:
        base = Path.home() / ".cache" / "huggingface" / "hub"
    return base / ("models--" + repo.replace("/", "--"))


def is_ready(repo: str) -> bool:
    try:
        from huggingface_hub import try_to_load_from_cache

        cfg = try_to_load_from_cache(repo, "config.json")
        weights = (  # mlx(맥): weights.*, faster-whisper(윈도우): model.bin
            try_to_load_from_cache(repo, "weights.safetensors")
            or try_to_load_from_cache(repo, "weights.npz")
            or try_to_load_from_cache(repo, "model.bin")
        )
        return isinstance(cfg, str) and isinstance(weights, str)
    except Exception:
        return False


class ModelDownload:
    def __init__(self, repo: str, on_change=None):
        self.repo = repo
        self.on_change = on_change
        self.state = "ready" if is_ready(repo) else "idle"  # idle / downloading / ready / error
        self.error = ""
        self._thread: threading.Thread | None = None
        self._done = threading.Event()
        if self.state == "ready":
            self._done.set()

    @property
    def percent(self) -> int:
        if self.state == "ready":
            return 100
        d = _cache_dir(self.repo)
        size = sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) if d.exists() else 0
        return min(99, int(size * 100 / APPROX_BYTES))

    def start(self) -> None:
        if self.state in ("ready", "downloading"):
            return
        self.state, self.error = "downloading", ""
        self._done.clear()
        self._thread = threading.Thread(target=self._run, name="model-download", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        log.info("받아쓰기 모델 내려받기 시작: %s", self.repo)
        for attempt in range(3):
            try:
                from huggingface_hub import snapshot_download

                snapshot_download(self.repo)
                self.state = "ready"
                log.info("받아쓰기 모델 준비 완료")
                break
            except Exception as e:
                self.state, self.error = "error", str(e)[:200]
                log.warning("모델 내려받기 실패(%d번째): %s", attempt + 1, e)
                time.sleep(30 * (attempt + 1))
        self._done.set()
        if self.on_change:
            self.on_change()

    def wait(self, timeout: float | None = None) -> bool:
        """내려받는 중이면 끝날 때까지 기다린다 (전사 단계에서). 준비됐으면 True."""
        if self.state == "downloading":
            self._done.wait(timeout)
        return self.state == "ready"
