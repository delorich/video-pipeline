"""One command: py -X utf8 run.py demo/script.json [--out demo/out] [--config config.json] [--no-upload]"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from vpipe import config, pipeline  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Script -> voice -> frames -> mp4 -> thumbnail -> upload (dry run in DEMO mode)")
    ap.add_argument("script", help="path to script.json")
    ap.add_argument("--out", default=str(ROOT / "demo" / "out"))
    ap.add_argument("--config", default=None, help="config JSON (see config.example.json); default = DEMO mode")
    ap.add_argument("--no-upload", action="store_true", help="skip stage 6")
    args = ap.parse_args()
    cfg = config.load_config(args.config)
    res = pipeline.run(args.script, args.out, cfg, do_upload=not args.no_upload)
    print(json.dumps({k: v for k, v in res.items() if k != "upload"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
