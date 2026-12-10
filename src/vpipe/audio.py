"""Placeholder sound for DEMO mode: a babble voice (one short tone burst per syllable) and a quiet synth pad.
No keys, no models, no network. Production swaps this for a real TTS (see tts.py) and a licensed track."""
from __future__ import annotations

import wave
import zlib

import numpy as np

from . import timing

SR = 24000


def _burst(freq: float, dur: float, sr: int = SR) -> np.ndarray:
    n = max(1, int(round(dur * sr)))
    t = np.arange(n) / sr
    glide = freq * (1 + 0.18 * np.sin(np.pi * t / dur))
    ph = 2 * np.pi * np.cumsum(glide) / sr
    sig = np.sin(ph) + 0.45 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)
    env = np.sin(np.pi * t / dur) ** 1.4
    return 0.32 * sig * env


def synth_line(text: str, pitch: float, sps: float = timing.SEC_PER_SYLLABLE, sr: int = SR) -> np.ndarray:
    """Babble clip whose length equals timing.spoken_duration(text)."""
    parts = []
    for w in text.split():
        for s in range(timing.syllables(w)):
            h = zlib.crc32(f"{w}{s}".encode("utf-8")) % 1000 / 1000.0  # deterministic pitch pattern
            tone = _burst(pitch * (0.85 + 0.45 * h), sps * 0.86, sr)
            n = int(round(sps * sr))
            seg = np.zeros(n)
            seg[: len(tone)] = tone[:n]
            parts.append(seg)
        pause = timing.pause_after(w)
        if pause:
            parts.append(np.zeros(int(round(pause * sr))))
    return np.concatenate(parts) if parts else np.zeros(1)


def synth_music(total: float, sr: int = SR) -> np.ndarray:
    """A soft chord pad (Am-F-C-G, 4 s per chord) with a slow attack."""
    chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
    n = int(total * sr)
    t = np.arange(n) / sr
    out = np.zeros(n)
    for k in range(int(total // 4) + 1):
        a, b = int(k * 4 * sr), min(n, int((k + 1) * 4 * sr))
        if a >= n:
            break
        tt = np.arange(b - a) / sr
        env = np.minimum(1.0, tt / 1.2) * np.minimum(1.0, (4 - tt) / 1.2)
        for f in chords[k % 4]:
            out[a:b] += env * np.sin(2 * np.pi * f * (t[a:b])) / 3
    return 0.4 * out


def mix_clips(clips: list, starts: list, total: float, sr: int = SR) -> np.ndarray:
    out = np.zeros(int(round(total * sr)) + 1)
    for clip, st in zip(clips, starts):
        a = int(round(st * sr))
        out[a:a + len(clip)] += clip[: len(out) - a]
    return out


def trim_silence(data: np.ndarray, sr: int = SR, thr: float = 0.01, keep: float = 0.04) -> np.ndarray:
    """Cut leading/trailing near-silence (keeps `keep` seconds) so clip length equals the audible speech."""
    idx = np.flatnonzero(np.abs(data) > thr)
    if len(idx) == 0:
        return data
    k = int(keep * sr)
    return data[max(0, idx[0] - k): idx[-1] + k + 1]


def normalize_peak(data: np.ndarray, peak: float = 0.85) -> np.ndarray:
    """Scale so the loudest sample hits `peak` (silence is left alone). SAPI renders quietly."""
    m = float(np.abs(data).max()) if len(data) else 0.0
    return data if m < 1e-6 else data * (peak / m)


def write_wav(path, data: np.ndarray, sr: int = SR) -> None:
    pcm = (np.clip(data, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def read_wav(path) -> tuple:
    with wave.open(str(path), "rb") as w:
        raw = w.readframes(w.getnframes())
        return np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32767, w.getframerate()
