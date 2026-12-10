"""Glue between script and timing: turns per-line clip durations into one timeline (lines, shots, subtitle chunks)."""
from __future__ import annotations

from dataclasses import dataclass

from . import timing
from .script import Script


@dataclass
class LineTiming:
    index: int
    scene: int
    speaker: str
    text: str
    emotion: str
    show: tuple
    start: float
    end: float
    words: list  # [(word, t0, t1)] in absolute video time


@dataclass
class Timeline:
    lines: list
    shots: list
    chunks: list
    total: float


def build_timeline(script: Script, durations: list, word_times: list | None = None, **span_kw) -> Timeline:
    """durations[i] = length of line i's audio clip. word_times[i] (optional) = real per-word timings relative
    to the clip start (prod TTS alignment); otherwise they are estimated from syllables."""
    if len(durations) != len(script.lines):
        raise ValueError("durations must match the number of lines")
    scene_starts = frozenset(i for i, ln in enumerate(script.lines) if i and ln.scene != script.lines[i - 1].scene)
    spans, total = timing.build_spans(durations, scene_starts=scene_starts, **span_kw)
    lines, chunks = [], []
    for ln, sp, i in zip(script.lines, spans, range(len(spans))):
        if word_times and word_times[i]:
            words = [(w, sp.start + a, sp.start + b) for w, a, b in word_times[i]]
        else:
            words = timing.word_timings(ln.text.split(), sp.start, sp.end)
        lines.append(LineTiming(ln.index, ln.scene, ln.speaker, ln.text, ln.emotion, ln.show, sp.start, sp.end, words))
        chunks += timing.split_subtitles(words)
    return Timeline(lines, timing.plan_shots(spans, total), chunks, total)
