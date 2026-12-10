"""Stage 1 - script: load and validate script.json, flatten it into numbered lines."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

EMOTIONS = ("calm", "worried", "happy", "surprised")
BG_KINDS = ("street", "rain", "alley", "door")
SHOW_TOKENS = ("box_held", "hold_open", "box_ground", "cat", "delivered")


@dataclass(frozen=True)
class Speaker:
    key: str
    name: str
    pitch: float  # Hz, used by the placeholder voice


@dataclass(frozen=True)
class Line:
    index: int
    scene: int
    speaker: str
    text: str
    emotion: str = "calm"
    show: tuple = ()


@dataclass
class Script:
    title: str
    hook: str
    language: str
    speakers: dict
    scene_ids: list
    scene_bg: list
    lines: list
    tags: list = field(default_factory=list)


def parse_script(data: dict) -> Script:
    for key in ("title", "speakers", "scenes"):
        if key not in data:
            raise ValueError(f"script: missing '{key}'")
    speakers = {}
    for key, spec in data["speakers"].items():
        speakers[key] = Speaker(key, str(spec.get("name", key)), float(spec.get("pitch", 150)))
    if not speakers:
        raise ValueError("script: no speakers")
    scene_ids, scene_bg, lines = [], [], []
    for si, scene in enumerate(data["scenes"]):
        bg = scene.get("bg")
        if bg not in BG_KINDS:
            raise ValueError(f"scene {si}: bg must be one of {BG_KINDS}, got {bg!r}")
        scene_ids.append(str(scene.get("id", f"s{si + 1}")))
        scene_bg.append(bg)
        for raw in scene.get("lines", []):
            who, text = raw.get("speaker"), str(raw.get("text", "")).strip()
            if who not in speakers:
                raise ValueError(f"line {len(lines)}: unknown speaker {who!r}")
            if not text:
                raise ValueError(f"line {len(lines)}: empty text")
            emotion = raw.get("emotion", "calm")
            if emotion not in EMOTIONS:
                raise ValueError(f"line {len(lines)}: emotion must be one of {EMOTIONS}")
            show = tuple(raw.get("show", ()))
            bad = [s for s in show if s not in SHOW_TOKENS]
            if bad:
                raise ValueError(f"line {len(lines)}: unknown show tokens {bad}")
            lines.append(Line(len(lines), si, who, text, emotion, show))
    if not lines:
        raise ValueError("script: no lines")
    return Script(str(data["title"]), str(data.get("hook", data["title"])), str(data.get("language", "ru")),
                  speakers, scene_ids, scene_bg, lines, list(data.get("tags", [])))


def load_script(path: str | Path) -> Script:
    with open(path, encoding="utf-8") as fh:
        return parse_script(json.load(fh))
