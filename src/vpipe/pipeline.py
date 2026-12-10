"""Orchestrator: runs the six stages in order and writes every intermediate artefact to the output folder."""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import assemble, audio, frames, thumbnail, timing, tts, upload
from .script import load_script
from .timeline import build_timeline


def run(script_path: str, out_dir: str, cfg: dict, log=print, do_upload: bool = True) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    clips_dir = out / "clips"
    clips_dir.mkdir(exist_ok=True)
    stage_sec = {}

    def stage(name):
        log(f"[{name}]")
        return time.time()

    def done(name, t0, note=""):
        stage_sec[name] = round(time.time() - t0, 2)
        log(f"    {note} ({stage_sec[name]} s)")

    t0 = stage("1/6 script")
    script = load_script(script_path)
    done("script", t0, f"'{script.title}': {len(script.scene_ids)} scenes, {len(script.lines)} lines")

    t0 = stage("2/6 tts")
    provider = tts.get_provider(cfg)
    clips = provider.synthesize(script.lines, script.speakers, clips_dir)
    tl = build_timeline(script, [c.duration for c in clips], [c.words for c in clips])
    voice, music = out / "voice.wav", out / "music.wav"
    tts.render_voice_track(clips, [ln.start for ln in tl.lines], tl.total, voice)
    audio.write_wav(music, audio.synth_music(tl.total))
    done("tts", t0, f"provider={provider.name}, voice track {tl.total:.1f} s")

    t0 = stage("3/6 frames")
    size = (int(cfg["video"]["width"] * frames.OVERSCAN), int(cfg["video"]["height"] * frames.OVERSCAN))
    bgs = frames.backgrounds_comfyui(script, cfg, size, out) if cfg["frames"]["backend"] == "comfyui" else None
    renderer = frames.Renderer(script, tl, cfg, bgs)
    lens = [s.t1 - s.t0 for s in tl.shots]
    done("frames", t0, f"{len(tl.shots)} shots, {min(lens):.1f}-{max(lens):.1f} s each, backend={cfg['frames']['backend']}")

    t0 = stage("4/6 assemble")
    video = out / "demo.mp4"
    assemble.encode(renderer, voice, music, video, cfg["video"]["crf"], progress=lambda i, n: log(f"    frame {i}/{n}"))
    (out / "subtitles.srt").write_text(timing.to_srt(tl.chunks), encoding="utf-8")
    dur = assemble.probe_duration(video)
    done("assemble", t0, f"{video.name}: {dur:.1f} s, {video.stat().st_size / 1e6:.1f} MB")

    t0 = stage("5/6 thumbnail")
    thumb = thumbnail.make_thumbnail(renderer, script.title, out / "thumbnail.png")
    done("thumbnail", t0, thumb.name)

    result = {"video": str(video), "duration": dur, "thumbnail": str(thumb), "shots": len(tl.shots), "stage_sec": stage_sec}
    if do_upload:
        t0 = stage("6/6 upload")
        res = upload.run(script, cfg, video, thumb)
        (out / "upload_request.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        done("upload", t0, "dry run: request written to upload_request.json" if res["dry_run"] else "uploaded")
        result["upload"] = res
    return result
