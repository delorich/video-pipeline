"""Pure timing helpers (no I/O): speech duration estimate, word timings, subtitle chunks, shot plan, SRT."""
from __future__ import annotations

import math
from dataclasses import dataclass

VOWELS = set("аеёиоуыэюяaeiouy")
PAUSES = {",": 0.10, ";": 0.14, ":": 0.14, "—": 0.08, ".": 0.30, "!": 0.30, "?": 0.32, "…": 0.38}
SENTENCE_END = ".!?…"
SEC_PER_SYLLABLE = 0.17
CAMS = ("push_in", "pan_left", "pull_out", "pan_right", "hold_low")


def syllables(word: str) -> int:
    """Rough syllable count: number of vowels, at least 1."""
    return max(1, sum(1 for ch in word.lower() if ch in VOWELS))


def pause_after(word: str) -> float:
    core = word.rstrip("\"'»)”’ ")
    if core.endswith("..."):
        return PAUSES["…"]
    return PAUSES.get(core[-1:], 0.0)


def word_weight(word: str, sps: float = SEC_PER_SYLLABLE) -> float:
    return syllables(word) * sps + pause_after(word)


def spoken_duration(text: str, sps: float = SEC_PER_SYLLABLE) -> float:
    return sum(word_weight(w, sps) for w in text.split())


def word_timings(words: list, start: float, end: float, sps: float = SEC_PER_SYLLABLE) -> list:
    """Spread words over [start, end] proportionally to their weight -> [(word, t0, t1)]."""
    if not words:
        return []
    weights = [word_weight(w, sps) for w in words]
    scale = (end - start) / sum(weights)
    out, t = [], start
    for w, wt in zip(words, weights):
        out.append((w, t, t + wt * scale))
        t += wt * scale
    return out


@dataclass(frozen=True)
class Span:
    start: float
    end: float


def build_spans(durations: list, gap: float = 0.35, lead: float = 0.5, tail: float = 0.9,
                scene_starts: frozenset = frozenset(), scene_gap: float = 0.3) -> tuple:
    """Place line clips one after another. Returns (spans, total_duration)."""
    spans, t = [], lead
    for i, d in enumerate(durations):
        if i > 0:
            t += gap + (scene_gap if i in scene_starts else 0.0)
        spans.append(Span(t, t + d))
        t += d
    return spans, t + tail


# ---------- subtitles ----------

def wrap_words(words: list, max_chars: int) -> list:
    lines, cur = [], ""
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= max_chars:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


@dataclass
class Chunk:
    start: float
    end: float
    lines: list
    words: list  # [(word, t0, t1)]


def split_subtitles(timed: list, max_chars: int = 22, max_lines: int = 2) -> list:
    """Group timed words into on-screen chunks of at most max_lines lines of max_chars."""
    chunks, cur = [], []

    def flush():
        if cur:
            chunks.append(Chunk(cur[0][1], cur[-1][2], wrap_words([w for w, _, _ in cur], max_chars), list(cur)))
            cur.clear()

    for item in timed:
        if cur and len(wrap_words([w for w, _, _ in cur + [item]], max_chars)) > max_lines:
            flush()
        cur.append(item)
        if len(cur) >= 2 and item[0].rstrip("\"'»)”’")[-1:] in SENTENCE_END:
            flush()
    flush()
    return chunks


def _fmt_srt(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def to_srt(chunks: list) -> str:
    blocks = []
    for i, c in enumerate(chunks, 1):
        blocks.append(f"{i}\n{_fmt_srt(c.start)} --> {_fmt_srt(c.end)}\n" + "\n".join(c.lines) + "\n")
    return "\n".join(blocks)


# ---------- shot plan ----------

def split_even(t0: float, t1: float, lo: float = 2.0, hi: float = 3.0, target: float = 2.5) -> list:
    """Cut [t0, t1] into equal shots. Prefer shot length inside [lo, hi], else closest to target."""
    dur = t1 - t0
    if dur <= 0:
        return []
    best, best_cost = 1, None
    for n in range(1, max(2, int(dur / 0.5) + 1)):
        seg = dur / n
        cost = abs(seg - target) + (0 if lo <= seg <= hi else 10)
        if best_cost is None or cost < best_cost:
            best, best_cost = n, cost
    seg = dur / best
    return [(t0 + i * seg, t0 + (i + 1) * seg) for i in range(best)]


@dataclass(frozen=True)
class Shot:
    t0: float
    t1: float
    line: int
    cam: str


def plan_shots(spans: list, total: float, lo: float = 2.0, hi: float = 3.0) -> list:
    """One window per line (from its start to the next line's start); each window is cut into 2-3 s shots.
    Windows tile [0, total] exactly, camera moves rotate so neighbours differ."""
    shots, n = [], 0
    for i, sp in enumerate(spans):
        a = 0.0 if i == 0 else sp.start
        b = total if i == len(spans) - 1 else spans[i + 1].start
        for t0, t1 in split_even(a, b, lo, hi):
            shots.append(Shot(t0, t1, i, CAMS[n % len(CAMS)]))
            n += 1
    return shots
