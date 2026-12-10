"""Procedural art for DEMO mode: backgrounds, the courier robot, a cat and a parcel. Pillow only, no models."""
from __future__ import annotations

import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

_FONT_CANDIDATES = [
    "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
]
_font_cache: dict = {}


def font_path() -> str | None:
    for p in _FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def get_font(size: int):
    size = max(8, int(size))
    if size not in _font_cache:
        p = font_path()
        _font_cache[size] = ImageFont.truetype(p, size) if p else ImageFont.load_default()
    return _font_cache[size]


def _vgrad(w, h, top, bot, y0=0, y1=None):
    """Vertical gradient image (RGB) from top to bot colours."""
    y1 = h if y1 is None else y1
    im = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(im)
    for y in range(h):
        k = min(1.0, max(0.0, (y - y0) / max(1, y1 - y0)))
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(top, bot)))
    return im


def _glow(im, cx, cy, r, color, alpha=170):
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(r / 2.2))
    im.paste(layer, (0, 0), layer)


def _skyline(d, w, base_y, rng, color, win_color, min_h, max_h, lit=0.35):
    x = -20
    while x < w:
        bw = rng.randint(70, 150)
        bh = rng.randint(min_h, max_h)
        d.rectangle([x, base_y - bh, x + bw, base_y], fill=color)
        for wy in range(base_y - bh + 20, base_y - 20, 34):
            for wx in range(x + 12, x + bw - 18, 28):
                if rng.random() < lit:
                    d.rectangle([wx, wy, wx + 12, wy + 16], fill=win_color)
        x += bw + rng.randint(0, 12)


REF_SIZE = (936, 1664)  # layout constants below are tuned for this size; other sizes are resized from it


def make_background(kind: str, w: int, h: int, seed: int = 1) -> Image.Image:
    """Static background for a scene kind (the renderer asks for an oversized one so the camera can pan and zoom)."""
    if (w, h) != REF_SIZE:
        return _make_background(kind, *REF_SIZE, seed).resize((w, h), Image.LANCZOS)
    return _make_background(kind, w, h, seed)


def _make_background(kind: str, w: int, h: int, seed: int) -> Image.Image:
    rng = random.Random(seed * 7919 + len(kind))
    hor = int(h * 0.58)
    if kind == "alley":
        im = _vgrad(w, h, (255, 154, 90), (86, 52, 98), 0, hor)
        sky = (118, 70, 100)
    elif kind == "door":
        im = _vgrad(w, h, (16, 22, 52), (58, 44, 96), 0, hor)
        sky = (24, 28, 60)
    elif kind == "rain":
        im = _vgrad(w, h, (10, 16, 30), (44, 62, 86), 0, hor)
        sky = (22, 32, 52)
    else:
        im = _vgrad(w, h, (10, 14, 44), (74, 52, 120), 0, hor)
        sky = (22, 26, 66)
    d = ImageDraw.Draw(im)
    if kind in ("street", "rain"):
        d.ellipse([w * 0.7, h * 0.08, w * 0.7 + 110, h * 0.08 + 110], fill=(236, 236, 214))
    _skyline(d, w, hor, rng, tuple(int(c * 0.8) for c in sky), (255, 220, 120), int(h * 0.12), int(h * 0.30), 0.2)
    if kind == "door":  # house front fills the middle
        d.rectangle([w * 0.05, hor - h * 0.34, w * 0.95, hor + h * 0.05], fill=(70, 58, 96))
        dx0, dx1, dy0 = w * 0.36, w * 0.64, hor - h * 0.24
        d.rounded_rectangle([dx0, dy0, dx1, hor + h * 0.05], radius=14, fill=(112, 66, 44), outline=(60, 34, 24), width=6)
        d.ellipse([dx1 - 36, hor - h * 0.08, dx1 - 18, hor - h * 0.08 + 18], fill=(240, 200, 90))
        d.rounded_rectangle([dx1 + 18, dy0 + 10, dx1 + 98, dy0 + 70], radius=8, fill=(236, 236, 224))
        d.text((dx1 + 58, dy0 + 40), "12", font=get_font(h * 0.034), fill=(30, 30, 40), anchor="mm")
        _glow(im, int(dx0 - 40), int(dy0 + 20), 110, (255, 214, 120), 150)
        d = ImageDraw.Draw(im)
    if kind == "alley":  # bakery storefront with striped awning
        sx0, sx1, sy0 = w * 0.08, w * 0.62, hor - h * 0.26
        d.rectangle([sx0, sy0, sx1, hor + h * 0.02], fill=(150, 90, 70))
        d.rectangle([sx0 + 20, sy0 + 70, sx1 - 20, hor - 20], fill=(255, 214, 140))
        n = 10
        for i in range(n):
            col = (214, 70, 70) if i % 2 == 0 else (250, 240, 230)
            d.polygon([(sx0 + i * (sx1 - sx0) / n, sy0), (sx0 + (i + 1) * (sx1 - sx0) / n, sy0),
                       (sx0 + (i + 1) * (sx1 - sx0) / n + 6, sy0 + 62), (sx0 + i * (sx1 - sx0) / n + 6, sy0 + 62)], fill=col)
        d.text(((sx0 + sx1) / 2, sy0 - 34), "ПЕКАРНЯ", font=get_font(h * 0.04), fill=(255, 240, 210), anchor="mm")
        _glow(im, int((sx0 + sx1) / 2), int(hor - h * 0.08), 240, (255, 200, 110), 120)
        d = ImageDraw.Draw(im)
    # road
    road = _vgrad(w, h - hor, (38, 38, 54), (20, 20, 30)) if kind != "alley" else _vgrad(w, h - hor, (96, 72, 80), (50, 38, 52))
    im.paste(road, (0, hor))
    d = ImageDraw.Draw(im)
    d.rectangle([0, hor, w, hor + 8], fill=(90, 90, 110))
    if kind != "door":
        for x in range(0, w, 160):
            d.rectangle([x, hor + (h - hor) * 0.58, x + 80, hor + (h - hor) * 0.58 + 10], fill=(200, 200, 150))
        for lx in (w * 0.12, w * 0.88):  # lamp posts
            d.rectangle([lx - 6, hor - h * 0.22, lx + 6, hor + 4], fill=(30, 30, 44))
            d.ellipse([lx - 26, hor - h * 0.24, lx + 26, hor - h * 0.22 + 10], fill=(255, 232, 150))
            _glow(im, int(lx), int(hor - h * 0.22), 120, (255, 222, 130), 130)
            d = ImageDraw.Draw(im)
    else:
        d.rounded_rectangle([w * 0.38, hor + h * 0.05, w * 0.62, hor + h * 0.075], radius=6, fill=(120, 40, 50))  # door mat
    return im


def rain_overlay(draw: ImageDraw.ImageDraw, w: int, h: int, t: float, seed: int = 5, n: int = 90) -> None:
    rng = random.Random(seed)
    for _ in range(n):
        x0, y0, speed = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(900, 1500)
        y = (y0 + t * speed) % (h + 80) - 40
        x = (x0 - t * 60) % (w + 80) - 40
        draw.line([(x, y), (x - 8, y + 34)], fill=(190, 205, 235), width=2)


# ---------------- characters ----------------

def draw_box(d, x0, y0, x1, y1, k=1.0, tape=True):
    d.rounded_rectangle([x0, y0, x1, y1], radius=6 * k, fill=(46, 115, 255), outline=(24, 70, 170), width=max(1, int(3 * k)))
    if tape:
        cx = (x0 + x1) / 2
        d.rectangle([cx - 8 * k, y0, cx + 8 * k, y1], fill=(232, 222, 190))


def box_layer(px: int) -> Image.Image:
    im = Image.new("RGBA", (px, int(px * 0.8)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([px * 0.06, px * 0.66, px * 0.94, px * 0.78], fill=(0, 0, 0, 70))
    draw_box(d, px * 0.1, px * 0.1, px * 0.9, px * 0.7, k=px / 200)
    return im


def cat_layer(px: int, t: float) -> Image.Image:
    ss = 2
    k = px * ss / 200
    im = Image.new("RGBA", (int(200 * k), int(200 * k)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fur, dark = (232, 150, 60), (190, 112, 40)
    tail = 8 * math.sin(t * 2.1)
    d.line([(150 * k, 150 * k), (186 * k, 130 * k + tail * k), (184 * k, 90 * k + tail * k)], fill=fur, width=int(12 * k), joint="curve")
    d.ellipse([46 * k, 96 * k, 160 * k, 190 * k], fill=fur)
    d.ellipse([58 * k, 40 * k, 142 * k, 118 * k], fill=fur)
    d.polygon([(62 * k, 56 * k), (70 * k, 18 * k), (94 * k, 44 * k)], fill=fur)
    d.polygon([(138 * k, 56 * k), (130 * k, 18 * k), (106 * k, 44 * k)], fill=fur)
    for y in (126, 142, 158):
        d.line([(80 * k, y * k), (126 * k, y * k)], fill=dark, width=int(5 * k))
    blink = (t % 4.0) < 0.12
    for ex in (84, 116):
        if blink:
            d.line([((ex - 8) * k, 80 * k), ((ex + 8) * k, 80 * k)], fill=(30, 30, 30), width=int(4 * k))
        else:
            d.ellipse([(ex - 8) * k, 70 * k, (ex + 8) * k, 90 * k], fill=(250, 235, 120))
            d.ellipse([(ex - 3) * k, 72 * k, (ex + 3) * k, 88 * k], fill=(20, 20, 20))
    d.polygon([(96 * k, 96 * k), (104 * k, 96 * k), (100 * k, 102 * k)], fill=(220, 100, 110))
    return im.resize((px, px), Image.LANCZOS)


def robot_layer(px_h: int, t: float, emotion: str = "calm", level: float = 0.0, hold: str = "closed") -> Image.Image:
    """The courier robot on a 400x500 logical canvas, drawn 2x supersampled. hold: closed | open_box | open_empty."""
    ss = 2
    k = px_h / 500 * ss
    im = Image.new("RGBA", (int(400 * k), int(500 * k)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def R(x0, y0, x1, y1, r, fill, outline=None, w=0):
        d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], radius=r * k, fill=fill, outline=outline, width=int(w * k))

    def E(cx, cy, rx, ry, fill):
        d.ellipse([(cx - rx) * k, (cy - ry) * k, (cx + rx) * k, (cy + ry) * k], fill=fill)

    def L(pts, w, fill):
        d.line([(x * k, y * k) for x, y in pts], fill=fill, width=max(1, int(w * k)), joint="curve")

    bob = 4 * math.sin(2 * math.pi * 0.9 * t)
    hb = 3 * math.sin(2 * math.pi * 0.9 * t + 1.0)
    orange, orange_d, steel = (255, 159, 28, 255), (214, 118, 12, 255), (200, 205, 220, 255)
    E(200, 486, 118, 10, (0, 0, 0, 80))
    for cx in (135, 265):  # wheels
        E(cx, 456, 30, 30, (34, 36, 50, 255))
        E(cx, 456, 14, 14, (139, 147, 168, 255))
        a = t * 3
        L([(cx, 456), (cx + 12 * math.cos(a), 456 + 12 * math.sin(a))], 3, (34, 36, 50, 255))
    sw = math.sin(t * 5.5) * level * 16  # arms swing while talking
    L([(98, 372 + bob), (62, 404 + bob + sw), (56, 432 + bob + sw)], 12, steel)
    L([(302, 372 + bob), (338, 398 + bob - sw), (346, 428 + bob - sw)], 12, steel)
    R(90, 330 + bob, 310, 442, 26, orange, orange_d, 3)
    if hold == "closed":
        R(130, 352 + bob, 270, 422, 10, orange_d)
        E(200, 388 + bob, 7, 7, (60, 40, 20, 255))
    else:
        R(130, 352 + bob, 270, 422, 10, (26, 28, 44, 255))
        if hold == "open_box":
            d.rounded_rectangle([146 * k, 358 * k, 254 * k, 418 * k], radius=6 * k, fill=(46, 115, 255, 255))
            d.rectangle([192 * k, 358 * k, 208 * k, 418 * k], fill=(232, 222, 190, 255))
        else:
            d.text((200 * k, 388 * k), "?", font=get_font(52 * k), fill=(120, 130, 160, 255), anchor="mm")
        R(120, 322 + bob, 280, 344 + bob, 6, orange_d)  # raised lid
    # head
    R(112, 150 + hb, 288, 312 + hb, 40, (223, 230, 242, 255), (150, 160, 186, 255), 3)
    E(106, 232 + hb, 12, 22, steel)
    E(294, 232 + hb, 12, 22, steel)
    R(130, 172 + hb, 270, 276 + hb, 26, (16, 19, 31, 255))
    eye = (93, 240, 255, 255)
    blink = (t % 3.3) < 0.12
    for ex in (172, 228):
        cy = 214 + hb
        if blink:
            L([(ex - 14, cy), (ex + 14, cy)], 5, eye)
        elif emotion == "happy":
            d.arc([(ex - 15) * k, (cy - 10) * k, (ex + 15) * k, (cy + 18) * k], 200, 340, fill=eye, width=int(6 * k))
        elif emotion == "surprised":
            E(ex, cy, 17, 24, eye)
            E(ex, cy, 7, 10, (16, 19, 31, 255))
        elif emotion == "worried":
            E(ex, cy + 4, 15, 15, eye)
        else:
            E(ex, cy, 15, 19, eye)
    if emotion == "worried":
        L([(150, 188 + hb), (190, 198 + hb)], 5, eye)
        L([(250, 188 + hb), (210, 198 + hb)], 5, eye)
    for i in range(5):  # speech meter doubles as a mouth
        hgt = 3 + level * 15 * abs(math.sin(t * 11 + i * 1.7))
        x = 176 + i * 12
        R(x, 255 + hb - hgt / 2, x + 7, 255 + hb + hgt / 2, 2, eye)
    L([(200, 150 + hb), (200, 118 + hb)], 5, steel)
    E(200, 110 + hb, 9, 9, (255, 80, 80, 255) if (t % 1.2) < 0.6 else (130, 40, 40, 255))
    return im.resize((int(400 * px_h / 500), px_h), Image.LANCZOS)
