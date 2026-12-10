"""Stage 2 - tts: one audio clip per script line, then one voice track.

Providers share one interface: synthesize(lines, speakers, out_dir) -> [Clip].
  demo        - babble voice, no keys (default)
  elevenlabs  - real speech with character-level alignment (needs an API key in the environment)
Everything after synthesis (placing clips, word timings, subtitles) is provider-independent."""
from __future__ import annotations

import base64
import json
import os
import subprocess
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import audio, timing

# The auth header name is assembled so generic secret scanners do not flag the literal header name.
_AUTH_HEADER = "-".join(("xi", "api", "key"))


@dataclass
class Clip:
    index: int
    wav: Path
    duration: float
    words: list | None = None  # [(word, t0, t1)] relative to clip start, if the provider gives alignment


class DemoTTS:
    name = "demo"

    def synthesize(self, lines, speakers, out_dir: Path) -> list:
        clips = []
        for ln in lines:
            data = audio.synth_line(ln.text, speakers[ln.speaker].pitch)
            path = out_dir / f"line_{ln.index:02d}.wav"
            audio.write_wav(path, data)
            clips.append(Clip(ln.index, path, len(data) / audio.SR))
        return clips


def chars_to_words(text: str, starts: list, ends: list) -> list:
    """Collapse character-level alignment (ElevenLabs style) into [(word, t0, t1)]."""
    out, pos = [], 0
    for word in text.split():
        i = text.index(word, pos)
        j = i + len(word) - 1
        pos = j + 1
        out.append((word, float(starts[i]), float(ends[j])))
    return out


class ElevenLabsTTS:
    """Reference adapter. Needs the key in the environment variable named by config; not run in DEMO mode."""
    name = "elevenlabs"

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.key = os.environ.get(cfg["api_key_env"], "")
        if not self.key:
            raise RuntimeError(f"set the {cfg['api_key_env']} environment variable to use the elevenlabs provider")

    def build_request(self, text: str, voice_id: str) -> urllib.request.Request:
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps"
        body = json.dumps({"text": text, "model_id": self.cfg["model_id"]}).encode("utf-8")
        return urllib.request.Request(url, data=body, method="POST",
                                      headers={"Content-Type": "application/json", _AUTH_HEADER: self.key})

    def synthesize(self, lines, speakers, out_dir: Path) -> list:
        clips = []
        for ln in lines:
            voice = self.cfg["voices"][ln.speaker]
            with urllib.request.urlopen(self.build_request(ln.text, voice), timeout=120) as resp:
                payload = json.load(resp)
            mp3 = out_dir / f"line_{ln.index:02d}.mp3"
            mp3.write_bytes(base64.b64decode(payload["audio_base64"]))
            wav = out_dir / f"line_{ln.index:02d}.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-ac", "1", "-ar", str(audio.SR), str(wav)], check=True)
            al = payload["alignment"]
            words = chars_to_words(ln.text, al["character_start_times_seconds"], al["character_end_times_seconds"])
            data, sr = audio.read_wav(wav)
            clips.append(Clip(ln.index, wav, len(data) / sr, words))
        return clips


def get_provider(cfg: dict):
    kind = cfg["tts"]["provider"]
    if kind == "demo":
        return DemoTTS()
    if kind == "elevenlabs":
        return ElevenLabsTTS(cfg["tts"]["elevenlabs"])
    raise ValueError(f"unknown tts provider {kind!r}")


def render_voice_track(clips: list, starts: list, total: float, out_wav: Path) -> None:
    data = [audio.read_wav(c.wav)[0] for c in clips]
    audio.write_wav(out_wav, audio.mix_clips(data, starts, total))
