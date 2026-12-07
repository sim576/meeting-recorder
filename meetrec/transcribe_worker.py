"""별도 프로세스에서 mlx-whisper 전사를 실행한다.

메뉴바 앱 프로세스에 모델(약 1.6GB)이 계속 올라가 있지 않도록, 전사가 끝나면 프로세스째 메모리를 반환한다.
사용법: python -m meetrec.transcribe_worker <wav> <out.json> <options.json>

언어 자동 판별(language: auto): 녹음 전체에서 말소리가 큰 30초 구간 여러 개를 골라 각각 언어를 판별하고,
후보 언어(기본 ko, en) 확률을 합쳐 가장 높은 언어로 전체를 전사한다.
Whisper 기본 동작(맨 앞 30초만 보고 판별)보다 미팅 시작 잡담·무음에 덜 흔들린다.
"""

from __future__ import annotations

import json
import sys

WINDOW_SEC = 30
SAMPLE_RATE = 16000
SILENCE_RMS = 0.003  # 이보다 조용한 구간은 판별에 쓰지 않음


def pick_windows(rms_by_start: list[tuple[int, float]], count: int, silence: float = SILENCE_RMS) -> list[int]:
    """말소리가 큰 구간부터 count개 (무음 구간 제외). 시작 위치 순으로 돌려준다."""
    loud = [(r, s) for s, r in rms_by_start if r >= silence]
    loud.sort(reverse=True)
    return sorted(s for _, s in loud[:count])


def choose_language(window_probs: list[dict[str, float]], candidates: list[str], fallback: str = "ko") -> tuple[str, dict]:
    """구간별 언어 확률을 합쳐 후보 중 가장 높은 언어를 고른다.

    돌려주는 값: (언어, {"scores": 후보별 평균 점수, "votes": 구간별 1등 언어 수, "windows": 구간 수})
    """
    cands = [c for c in candidates if c] or None
    totals: dict[str, float] = {}
    votes: dict[str, int] = {}
    for probs in window_probs:
        pool = {k: v for k, v in probs.items() if cands is None or k in cands}
        s = sum(pool.values())
        if s <= 0:
            continue
        for k, v in pool.items():
            totals[k] = totals.get(k, 0.0) + v / s
        top = max(pool, key=pool.get)
        votes[top] = votes.get(top, 0) + 1
    n = len(window_probs)
    if not totals:
        return fallback, {"scores": {}, "votes": {}, "windows": n}
    lang = max(totals, key=totals.get)
    scores = {k: round(v / max(n, 1), 3) for k, v in sorted(totals.items(), key=lambda kv: -kv[1])[:5]}
    return lang, {"scores": scores, "votes": votes, "windows": n}


def load_wav(wav: str):
    """16kHz WAV → float32 배열 (ffmpeg 없이)."""
    from meetrec.audio import read_wav_mono_f32

    return read_wav_mono_f32(wav)


def detect_language(audio, model_path: str, candidates: list[str], windows: int = 8) -> tuple[str, dict]:
    import mlx.core as mx
    import numpy as np
    from mlx_whisper.audio import N_FRAMES, log_mel_spectrogram, pad_or_trim
    from mlx_whisper.transcribe import ModelHolder

    model = ModelHolder.get_model(model_path, mx.float16)  # 전사에서 그대로 다시 쓴다 (한 번만 로드)
    audio = np.asarray(audio, dtype=np.float32)
    win = WINDOW_SEC * SAMPLE_RATE
    if len(audio) <= win:
        starts = [0]
    else:
        n = min(max(windows * 3, 1), len(audio) // win + 1)
        starts = sorted({int(x) for x in np.linspace(0, len(audio) - win, num=n)})
    rms = [(s, float(np.sqrt(np.mean(audio[s:s + win] ** 2)))) for s in starts]
    chosen = pick_windows(rms, windows)
    probs = []
    for s in chosen:
        mel = log_mel_spectrogram(mx.array(audio[s:s + win]), n_mels=model.dims.n_mels)
        mel = pad_or_trim(mel, N_FRAMES, axis=-2).astype(mx.float16)
        _, p = model.detect_language(mel)
        probs.append(p)
    return choose_language(probs, candidates, fallback=(candidates or ["ko"])[0])


def main() -> int:
    wav, out_json, opts_json = sys.argv[1], sys.argv[2], sys.argv[3]
    with open(opts_json, encoding="utf-8") as f:
        opts = json.load(f)

    import mlx_whisper

    audio = load_wav(wav)
    language = (opts.get("language") or "auto").strip().lower()
    detection = None
    if language in ("", "auto"):
        language, detection = detect_language(audio, opts["model"], opts.get("languages") or ["ko", "en"])
    prompts = opts.get("prompts") or {}
    prompt = prompts.get(language) or None  # 언어별 힌트 문장 (없는 언어면 힌트 없이)

    result = mlx_whisper.transcribe(
        audio,
        path_or_hf_repo=opts["model"],
        language=language,
        initial_prompt=prompt,
        condition_on_previous_text=False,  # 같은 문장이 반복되는 환각을 줄인다
        verbose=None,
    )
    segments = [
        {
            "start": float(s["start"]),
            "end": float(s["end"]),
            "text": s["text"].strip(),
            "no_speech_prob": float(s.get("no_speech_prob", 0.0)),
            "avg_logprob": float(s.get("avg_logprob", 0.0)),
        }
        for s in result.get("segments", [])
    ]
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({"language": language, "detection": detection, "segments": segments}, f, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
