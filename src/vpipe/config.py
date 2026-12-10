"""Config: built-in defaults, optionally overridden by a JSON file (config.json is git-ignored)."""
from __future__ import annotations

import copy
import json
from pathlib import Path

DEFAULTS = {
    "mode": "demo",
    "video": {"width": 720, "height": 1280, "fps": 24, "crf": 28},
    "tts": {"provider": "auto", "sapi": {"voice": "Microsoft Irina Desktop", "culture": "ru-RU", "rate_pct": 15},
            "elevenlabs": {"api_key_env": "ELEVENLABS_API_KEY", "model_id": "MODEL_ID_PLACEHOLDER", "voices": {}}},
    "frames": {"backend": "procedural", "comfyui": {"url": "http://127.0.0.1:8188", "workflow": "workflows/background.json", "timeout_sec": 300}},
    "upload": {"dry_run": True, "privacy": "private", "category_id": "24", "token_env": "VP_YT_ACCESS_TOKEN", "ai_disclosure": True},
}


def deep_merge(base: dict, extra: dict) -> dict:
    """Return base updated recursively with extra (inputs are not mutated)."""
    out = copy.deepcopy(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def load_config(path: str | Path | None = None) -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    if path:
        with open(path, encoding="utf-8") as fh:
            cfg = deep_merge(cfg, json.load(fh))
    if cfg["mode"] not in ("demo", "prod"):
        raise ValueError("mode must be 'demo' or 'prod'")
    if cfg["mode"] == "demo":  # demo never touches paid services or the network
        if cfg["tts"]["provider"] == "elevenlabs":
            cfg["tts"]["provider"] = "auto"  # auto never picks the paid service in demo mode
        cfg["frames"]["backend"] = "procedural"
        cfg["upload"]["dry_run"] = True
    return cfg
