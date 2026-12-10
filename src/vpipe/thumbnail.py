"""Stage 5 - thumbnail: a still from the most expressive moment plus a short, large headline."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from . import draw, timing


def pick_moment(tl) -> float:
    """Prefer the middle of the first 'surprised' line, else the middle of the video."""
    for ln in tl.lines:
        if ln.emotion == "surprised":
            return (ln.start + ln.end) / 2
    return tl.total / 2


def split_title(title: str, max_chars: int = 14, max_lines: int = 3) -> list:
    lines = timing.wrap_words(title.upper().split(), max_chars)
    if len(lines) > max_lines:  # keep the first lines, fold the tail into the last one
        lines = lines[: max_lines - 1] + [" ".join(lines[max_lines - 1:])]
    return lines


def fit_size(text: str, max_width: float, start: int, measure, step: int = 4, floor: int = 24) -> int:
    """Largest font size <= start such that measure(text, size) <= max_width."""
    size = start
    while size > floor and measure(text, size) > max_width:
        size -= step
    return size


def make_thumbnail(renderer, title: str, out: Path) -> Path:
    img = renderer.frame(pick_moment(renderer.tl)).convert("RGBA")
    W, H = img.size
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(int(H * 0.5)):  # dark gradient behind the headline
        sd.line([(0, y), (W, y)], fill=(0, 0, 0, int(190 * (1 - y / (H * 0.5)))))
    img = Image.alpha_composite(img, shade)
    d = ImageDraw.Draw(img)
    lines = split_title(title)
    measure = lambda s, size: d.textlength(s, font=draw.get_font(size))  # noqa: E731
    size = min(fit_size(s, W * 0.9, int(W * 0.17), measure) for s in lines)
    y = int(H * 0.06)
    for i, s in enumerate(lines):
        d.text((W / 2, y), s, font=draw.get_font(size), fill=(255, 214, 0, 255) if i == len(lines) - 1 else (255, 255, 255, 255),
               anchor="mt", stroke_width=max(4, size // 12), stroke_fill=(0, 0, 0, 255))
        y += int(size * 1.12)
    img.convert("RGB").save(out)
    return out
