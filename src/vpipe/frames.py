"""Stage 3 - frames: turn the timeline into pictures.

backend "procedural" (DEMO): gradient/skyline backgrounds + a drawn robot + burned-in subtitles, rendered with Pillow.
backend "comfyui" (prod): scene backgrounds come from a local ComfyUI server (see backgrounds_comfyui); the
character, camera moves, subtitles and overlays below stay the same code path."""
from __future__ import annotations

import bisect
import math
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

from . import draw
from .script import Script
from .timeline import Timeline

OVERSCAN = 1.3  # backgrounds are rendered this much larger than the frame so the camera can pan and zoom
CAM_ZOOM = {"push_in": (1.0, 1.14), "pull_out": (1.14, 1.0), "pan_left": (1.08, 1.08), "pan_right": (1.08, 1.08), "hold_low": (1.04, 1.04)}


def ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def camera_window(cam: str, p: float, w: int, h: int) -> tuple:
    """Crop box (x0, y0, x1, y1) inside the overscanned background for camera move `cam` at progress p in [0, 1]."""
    z0, z1 = CAM_ZOOM[cam]
    z = z0 + (z1 - z0) * ease(p)
    bw, bh = w * OVERSCAN, h * OVERSCAN
    ww, wh = w * 1.15 / z, h * 1.15 / z
    cx, cy = bw / 2, bh / 2
    slack = (bw - ww) / 2
    if cam == "pan_left":
        cx += slack * (0.8 - 1.6 * ease(p))
    elif cam == "pan_right":
        cx += slack * (-0.8 + 1.6 * ease(p))
    if cam == "hold_low":
        cy += (bh - wh) * 0.12
    return (cx - ww / 2, cy - wh / 2, cx + ww / 2, cy + wh / 2), z


class Renderer:
    def __init__(self, script: Script, tl: Timeline, cfg: dict, backgrounds: dict | None = None):
        self.script, self.tl = script, tl
        self.W, self.H, self.fps = cfg["video"]["width"], cfg["video"]["height"], cfg["video"]["fps"]
        self.shot_t0 = [s.t0 for s in tl.shots]
        self.chunk_win = []  # (start, end, chunk): subtitles linger a little but never overlap the next chunk
        for i, c in enumerate(tl.chunks):
            nxt = tl.chunks[i + 1].start if i + 1 < len(tl.chunks) else 1e9
            self.chunk_win.append((c.start, min(c.end + 0.25, nxt), c))
        self.chunk_t0 = [c[0] for c in self.chunk_win]
        self.bg = {}
        size = (int(self.W * OVERSCAN), int(self.H * OVERSCAN))
        for si, kind in enumerate(script.scene_bg):
            self.bg[si] = (backgrounds or {}).get(si) or draw.make_background(kind, size[0], size[1], seed=si + 1)
        self.vignette = self._vignette()

    def _vignette(self):
        small = Image.radial_gradient("L").resize((self.W, self.H))  # 0 in the centre -> 255 at the edge
        return small.point(lambda v: max(0, int((v - 120) * 0.9)))

    # ---- lookups ----
    def shot_at(self, t: float):
        return self.tl.shots[max(0, min(len(self.tl.shots) - 1, bisect.bisect_right(self.shot_t0, t) - 1))]

    def speaking(self, t: float):
        """(line timing, active word index or None) for the line being spoken at t."""
        for ln in self.tl.lines:
            if ln.start <= t < ln.end:
                for wi, (_, a, b) in enumerate(ln.words):
                    if a <= t < b:
                        return ln, wi
                return ln, None
        return None, None

    def level(self, t: float, ln, wi) -> float:
        if ln is None or wi is None:
            return 0.0
        _, a, _b = ln.words[wi]
        return 0.55 + 0.45 * abs(math.sin((t - a) * 18))

    # ---- drawing ----
    def frame(self, t: float) -> Image.Image:
        W, H = self.W, self.H
        shot = self.shot_at(t)
        ln_shot = self.tl.lines[shot.line]
        p = (t - shot.t0) / max(1e-6, shot.t1 - shot.t0)
        box, z = camera_window(shot.cam, p, W, H)
        img = self.bg[ln_shot.scene].crop(tuple(int(v) for v in box)).resize((W, H), Image.BILINEAR)
        if self.script.scene_bg[ln_shot.scene] == "rain":
            rd = ImageDraw.Draw(img)
            draw.rain_overlay(rd, W, H, t)
        speak_ln, wi = self.speaking(t)
        cur = speak_ln or ln_shot
        talking_robot = speak_ln is not None and speak_ln.speaker == "robot"
        level = self.level(t, speak_ln, wi) if talking_robot else 0.0
        show = set(cur.show)
        base_y = int(H * 0.70)
        # props on the ground
        if "box_ground" in show or "delivered" in show:
            bpx = int(W * (0.25 if "delivered" in show else 0.22))
            bl = draw.box_layer(bpx)
            bx = int(W * (0.70 if "delivered" in show else 0.66))
            img.paste(bl, (bx, base_y - int(bl.height * 0.86)), bl)
            if "cat" in show:
                cl = draw.cat_layer(int(W * 0.2), t)
                img.paste(cl, (bx + int(bpx * 0.1), base_y - int(bl.height * 0.86) - int(cl.height * 0.62)), cl)
        elif "cat" in show:
            cl = draw.cat_layer(int(W * 0.24), t)
            img.paste(cl, (int(W * 0.66), base_y - int(cl.height * 0.9)), cl)
        # robot
        hold = "open_box" if "box_held" in show else ("open_empty" if "hold_open" in show else "closed")
        rz = 1 + (z - 1) * 1.4
        rh = int(H * 0.36 * rz)
        rob = draw.robot_layer(rh, t, cur.emotion if cur.speaker == "robot" else "calm", level, hold)
        rx = int(W * 0.36 - rob.width / 2 + (W * 0.02) * math.sin(t * 0.7))
        img.paste(rob, (rx, base_y - rh), rob)
        img.paste((0, 0, 0), (0, 0), self.vignette)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        self._hook(od, t)
        if speak_ln is not None and speak_ln.speaker != "robot":
            self._dispatcher(od, t, self.script.speakers[speak_ln.speaker].name)
        self._subtitles(od, t)
        img.paste(ov, (0, 0), ov)
        return img

    def _hook(self, od, t: float):
        if t > 2.8:
            return
        a = 255 if t < 2.3 else int(255 * (2.8 - t) / 0.5)
        f = draw.get_font(self.W * 0.085)
        words, lines, cur = self.script.hook.upper().split(), [], ""
        for w in words:
            if cur and od.textlength(cur + " " + w, font=f) > self.W * 0.88:
                lines.append(cur)
                cur = w
            else:
                cur = (cur + " " + w).strip()
        lines.append(cur)
        y = int(self.H * 0.07)
        for ln in lines:
            od.text((self.W / 2, y), ln, font=f, fill=(255, 255, 255, a), anchor="mt", stroke_width=6, stroke_fill=(0, 0, 0, a))
            y += int(self.W * 0.1)

    def _dispatcher(self, od, t: float, name: str):
        W, H = self.W, self.H
        x0, y0, x1, y1 = W * 0.12, H * 0.2, W * 0.88, H * 0.2 + W * 0.2
        od.rounded_rectangle([x0, y0, x1, y1], radius=22, fill=(10, 12, 24, 205), outline=(93, 240, 255, 255), width=3)
        od.text((x0 + 26, (y0 + y1) / 2), name.upper(), font=draw.get_font(W * 0.042), fill=(93, 240, 255, 255), anchor="lm")
        for i in range(9):
            hgt = 8 + 30 * abs(math.sin(t * 9 + i * 1.3))
            cx = x1 - 190 + i * 18
            od.rounded_rectangle([cx, (y0 + y1) / 2 - hgt / 2, cx + 9, (y0 + y1) / 2 + hgt / 2], radius=3, fill=(93, 240, 255, 255))

    def _subtitles(self, od, t: float):
        i = bisect.bisect_right(self.chunk_t0, t) - 1
        if i < 0:
            return
        s, e, c = self.chunk_win[i]
        if not (s - 0.02 <= t <= e):
            return
        f = draw.get_font(self.W * 0.072)
        lh = int(self.W * 0.092)
        y = int(self.H * 0.76)
        wi_global = 0
        for line in c.lines:
            ws = line.split()
            widths = [od.textlength(w, font=f) for w in ws]
            space = od.textlength(" ", font=f)
            x = (self.W - (sum(widths) + space * (len(ws) - 1))) / 2
            for w, wd in zip(ws, widths):
                _, a, b = c.words[wi_global]
                on = a <= t < b
                od.text((x, y), w, font=f, fill=(255, 214, 0, 255) if on else (255, 255, 255, 255), stroke_width=5, stroke_fill=(0, 0, 0, 255))
                x += wd + space
                wi_global += 1
            y += lh

    def iter_frames(self):
        n = int(self.tl.total * self.fps)
        for i in range(n):
            yield self.frame(i / self.fps)


# ---------- production backend: ComfyUI backgrounds ----------

def backgrounds_comfyui(script: Script, cfg: dict, size: tuple, out_dir: Path) -> dict:
    """Ask a local ComfyUI server for one empty-scene background per scene (prod only; needs a GPU server).
    The workflow JSON is exported from ComfyUI in API format; the nodes marked below are patched per scene."""
    c = cfg["frames"]["comfyui"]
    wf_path = Path(c["workflow"])
    if not wf_path.exists():
        raise FileNotFoundError(f"ComfyUI workflow template not found: {wf_path}")
    template = json.loads(wf_path.read_text(encoding="utf-8"))
    out = {}
    for si, kind in enumerate(script.scene_bg):
        wf = json.loads(json.dumps(template))
        for node in wf.values():  # nodes carry a title that says which input is the prompt / seed / size
            title = node.get("_meta", {}).get("title", "")
            if title == "PROMPT":
                node["inputs"]["text"] = f"empty {kind} scene, no people, detailed 2D cartoon background, vertical"
            elif title == "SEED":
                node["inputs"]["seed"] = 1000 + si
            elif title == "SIZE":
                node["inputs"].update(width=size[0], height=size[1])
        req = urllib.request.Request(c["url"] + "/prompt", data=json.dumps({"prompt": wf}).encode(), headers={"Content-Type": "application/json"})
        pid = json.load(urllib.request.urlopen(req, timeout=30))["prompt_id"]
        deadline = time.time() + c["timeout_sec"]
        while time.time() < deadline:
            hist = json.load(urllib.request.urlopen(f"{c['url']}/history/{pid}", timeout=30))
            if pid in hist:
                img = next(iter(next(iter(hist[pid]["outputs"].values()))["images"]))
                q = urllib.parse.urlencode({"filename": img["filename"], "subfolder": img["subfolder"], "type": img["type"]})
                path = out_dir / f"bg_{si}.png"
                path.write_bytes(urllib.request.urlopen(f"{c['url']}/view?{q}", timeout=60).read())
                out[si] = Image.open(path).convert("RGB").resize(size)
                break
            time.sleep(2)
        else:
            raise TimeoutError(f"ComfyUI did not finish scene {si}")
    return out
