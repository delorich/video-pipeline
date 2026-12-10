"""Stage 4 - assemble: pipe rendered frames into ffmpeg, mix voice + music, encode H.264/AAC 9:16.

The mix follows one rule: amix with normalize=0 plus a limiter. No auto-leveller, no loudness normaliser and no
sidechain: those pumped the voice in tests, so the music is simply set well under the speech."""
from __future__ import annotations

import subprocess
from pathlib import Path


def build_filter(total: float, music_db: float = -17.0) -> str:
    fade_out = max(0.0, total - 1.2)
    return (
        f"[1:a]aresample=48000[v];"
        f"[2:a]aresample=48000,highpass=f=80,lowpass=f=6000,volume={music_db}dB,"
        f"afade=t=in:d=1.2,afade=t=out:st={fade_out:.2f}:d=1.1[m];"
        f"[v][m]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.85[a]"
    )


def build_cmd(w: int, h: int, fps: int, voice: Path, music: Path, out: Path, total: float, crf: int = 28) -> list:
    return [
        "ffmpeg", "-v", "error", "-y", "-nostdin",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
        "-i", str(voice), "-i", str(music),
        "-filter_complex", build_filter(total),
        "-map", "0:v", "-map", "[a]",
        "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "64k", "-t", f"{total:.2f}", "-movflags", "+faststart", str(out),
    ]


def encode(renderer, voice: Path, music: Path, out: Path, crf: int = 28, progress=None) -> None:
    cmd = build_cmd(renderer.W, renderer.H, renderer.fps, voice, music, out, renderer.tl.total, crf)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(renderer.tl.total * renderer.fps)
    try:
        for i, frame in enumerate(renderer.iter_frames()):
            proc.stdin.write(frame.tobytes())
            if progress and i % 120 == 0:
                progress(i, n)
        proc.stdin.close()
    except BrokenPipeError:
        pass
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")


def probe_duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())
