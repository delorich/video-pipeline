import shutil
import tempfile
import unittest
from pathlib import Path

import _bootstrap
from vpipe import assemble, config, pipeline


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not installed")
class SmokeTest(unittest.TestCase):
    def test_tiny_end_to_end(self):
        import json
        cfg = config.load_config()
        cfg["tts"]["provider"] = "tone"  # deterministic and fast; SAPI has its own test
        cfg["video"].update(width=144, height=256, fps=8)
        tmp = Path(tempfile.mkdtemp())
        try:
            data = {"title": "Tiny", "hook": "Tiny test", "speakers": {"a": {"pitch": 150}},
                    "scenes": [{"bg": "rain", "lines": [{"speaker": "a", "text": "Раз два три.", "emotion": "surprised"}]},
                               {"bg": "alley", "lines": [{"speaker": "a", "text": "Четыре пять.", "show": ["cat", "box_ground"]}]}]}
            sp = tmp / "s.json"
            sp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            res = pipeline.run(str(sp), str(tmp / "out"), cfg, log=lambda *_: None)
            video = Path(res["video"])
            self.assertTrue(video.exists())
            self.assertAlmostEqual(assemble.probe_duration(video), res["duration"], places=2)
            self.assertTrue((tmp / "out" / "thumbnail.png").exists())
            self.assertTrue(res["upload"]["dry_run"])
            self.assertTrue((tmp / "out" / "subtitles.srt").read_text(encoding="utf-8").startswith("1\n"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
