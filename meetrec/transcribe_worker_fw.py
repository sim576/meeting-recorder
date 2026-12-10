"""별도 프로세스에서 faster-whisper(CPU) 전사를 실행한다 — 애플 칩이 없는 윈도우용.

transcribe_worker.py(mlx, 맥)와 입력·출력 형식이 같다.
사용법: python -m meetrec.transcribe_worker_fw <wav> <out.json> <options.json>
       (윈도우 설치본: MeetingRecorder.exe --transcribe-worker <wav> <out.json> <options.json>)
"""

from __future__ import annotations

import json
import os
import sys

from meetrec.transcribe_worker import SAMPLE_RATE, WINDOW_SEC, choose_language, load_wav, pick_windows


def _threads() -> int:
    return max(1, min(8, os.cpu_count() or 4))


def load_model(repo: str):
    from faster_whisper import WhisperModel

    return WhisperModel(repo, device="cpu", compute_type="int8", cpu_threads=_threads())


def detect_language(model, audio, candidates: list[str], windows: int = 8) -> tuple[str, dict]:
    """녹음에서 말소리가 큰 30초 구간 여러 개의 언어 확률을 합쳐 고른다 (맥과 같은 방식)."""
    import numpy as np

    audio = np.asarray(audio, dtype=np.float32)
    win = WINDOW_SEC * SAMPLE_RATE
    if len(audio) <= win:
        starts = [0]
    else:
        n = min(max(windows * 3, 1), len(audio) // win + 1)
        starts = sorted({int(x) for x in np.linspace(0, len(audio) - win, num=n)})
    rms = [(s, float(np.sqrt(np.mean(audio[s:s + win] ** 2)))) for s in starts]
    probs = []
    for s in pick_windows(rms, windows):
        _, _, all_probs = model.detect_language(audio[s:s + win])
        probs.append({str(k): float(v) for k, v in all_probs})
    return choose_language(probs, candidates, fallback=(candidates or ["ko"])[0])


def main() -> int:
    wav, out_json, opts_json = sys.argv[1], sys.argv[2], sys.argv[3]
    with open(opts_json, encoding="utf-8") as f:
        opts = json.load(f)

    audio = load_wav(wav)
    model = load_model(opts["model"])
    language = (opts.get("language") or "auto").strip().lower()
    detection = None
    if language in ("", "auto"):
        language, detection = detect_language(model, audio, opts.get("languages") or ["ko", "en"])
    prompt = (opts.get("prompts") or {}).get(language) or None

    segments_iter, _info = model.transcribe(
        audio,
        language=language,
        initial_prompt=prompt,
        condition_on_previous_text=False,  # 같은 문장이 반복되는 환각을 줄인다
        vad_filter=True,                   # 무음 구간은 건너뛴다 (CPU라서 시간도 줄어든다)
        beam_size=5,
    )
    segments = [
        {
            "start": float(s.start),
            "end": float(s.end),
            "text": s.text.strip(),
            "no_speech_prob": float(s.no_speech_prob),
            "avg_logprob": float(s.avg_logprob),
        }
        for s in segments_iter
    ]
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({"language": language, "detection": detection, "segments": segments}, f, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
