"""Stage 6 - upload: YouTube Data API v3 resumable upload. DEMO mode only prints the request (dry run).

The OAuth access token is read from the environment variable named in config. Obtaining and refreshing that
token is deliberately outside this repo: keep client files and tokens out of git."""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

INIT_URL = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"


def build_metadata(script, cfg: dict) -> dict:
    up = cfg["upload"]
    tags = list(script.tags) + ["shorts"]
    return {
        "snippet": {
            "title": script.title[:100],
            "description": f"{script.title}\n\nA fictional story made with an automated pipeline.\n#Shorts",
            "tags": tags,
            "categoryId": up["category_id"],
            "defaultLanguage": script.language,
        },
        "status": {
            "privacyStatus": up["privacy"],
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": bool(up.get("ai_disclosure", True)),
        },
    }


def build_init_request(meta: dict, file_size: int, token: str | None) -> dict:
    """Describe the first (session-opening) request of a resumable upload. The token is masked in the description."""
    return {
        "method": "POST",
        "url": INIT_URL,
        "headers": {
            "Authorization": "Bearer " + ("<redacted>" if token is None else token),
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(file_size),
        },
        "body": meta,
    }


def mask(req: dict) -> dict:
    out = dict(req)
    out["headers"] = dict(req["headers"], Authorization="Bearer <redacted>")
    return out


def run(script, cfg: dict, video: Path, thumb: Path | None = None) -> dict:
    up = cfg["upload"]
    meta = build_metadata(script, cfg)
    size = Path(video).stat().st_size
    if up["dry_run"]:
        req = mask(build_init_request(meta, size, None))
        return {"dry_run": True, "request": req, "then": ["PUT <video bytes> to the session URL from the Location header",
                                                          "POST thumbnails.set with " + (thumb.name if thumb else "no thumbnail")]}
    token = os.environ.get(up["token_env"], "")
    if not token:
        raise RuntimeError(f"set {up['token_env']} to a valid access token or keep dry_run=true")
    req = build_init_request(meta, size, token)
    r = urllib.request.Request(req["url"], data=json.dumps(meta).encode("utf-8"), headers=req["headers"], method="POST")
    session = urllib.request.urlopen(r, timeout=60).headers["Location"]
    put = urllib.request.Request(session, data=Path(video).read_bytes(), method="PUT", headers={"Content-Type": "video/mp4"})
    with urllib.request.urlopen(put, timeout=600) as resp:
        return {"dry_run": False, "response": json.load(resp)}
