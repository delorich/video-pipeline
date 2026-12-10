import json
import unittest
from types import SimpleNamespace

import _bootstrap  # noqa: F401
from vpipe import assemble, audio, config, thumbnail, timing, tts, upload
from vpipe.script import parse_script


class AudioTests(unittest.TestCase):
    def test_synth_line_length_matches_estimate(self):
        text = "Меня зовут Зип, я курьер."
        data = audio.synth_line(text, 200)
        self.assertAlmostEqual(len(data) / audio.SR, timing.spoken_duration(text), delta=0.05)
        self.assertLessEqual(abs(data).max(), 1.0)

    def test_mix_clips_places_at_start(self):
        import numpy as np
        out = audio.mix_clips([np.ones(10)], [0.5], 1.0, sr=100)
        self.assertEqual(out[49], 0)
        self.assertEqual(out[50], 1)

    def test_music_length_and_level(self):
        m = audio.synth_music(5.0)
        self.assertEqual(len(m), 5 * audio.SR)
        self.assertLess(abs(m).max(), 0.6)


class TtsTests(unittest.TestCase):
    def test_chars_to_words(self):
        text = "ab cd"
        starts = [0.0, 0.1, 0.2, 0.3, 0.4]
        ends = [0.1, 0.2, 0.3, 0.4, 0.5]
        self.assertEqual(tts.chars_to_words(text, starts, ends), [("ab", 0.0, 0.2), ("cd", 0.3, 0.5)])

    def test_elevenlabs_needs_key_and_keeps_it_out_of_body(self):
        import os
        cfg = {"api_key_env": "VP_TEST_NO_SUCH_KEY", "model_id": "M", "voices": {}}
        os.environ.pop("VP_TEST_NO_SUCH_KEY", None)
        with self.assertRaises(RuntimeError):
            tts.ElevenLabsTTS(cfg)
        os.environ["VP_TEST_NO_SUCH_KEY"] = "dummy-value"
        try:
            req = tts.ElevenLabsTTS(cfg).build_request("hi", "VOICE")
        finally:
            del os.environ["VP_TEST_NO_SUCH_KEY"]
        self.assertNotIn(b"dummy-value", req.data)
        self.assertIn("VOICE", req.full_url)

    def test_pitch_semitones(self):
        self.assertAlmostEqual(tts.pitch_semitones(165), 0.0)
        self.assertGreater(tts.pitch_semitones(210), 0)
        self.assertLess(tts.pitch_semitones(120), 0)
        self.assertEqual(tts.pitch_semitones(10000), 6.0)
        self.assertEqual(tts.pitch_semitones(1), -6.0)

    def test_build_ssml(self):
        x = tts.build_ssml("Тут <тег> & всё", 210, 15)
        self.assertIn('rate="+15%"', x)
        self.assertRegex(x, r'pitch="[+-]\d+st"')  # whole semitones only
        self.assertIn("&lt;тег&gt; &amp;", x)
        self.assertIn('xml:lang="ru-RU"', x)
        import xml.dom.minidom
        xml.dom.minidom.parseString(x)  # well-formed

    def test_pick_voice(self):
        listing = "Microsoft Zira Desktop|en-US\nMicrosoft Irina Desktop|ru-RU\n"
        self.assertEqual(tts.pick_voice(listing, "Microsoft Irina Desktop"), "Microsoft Irina Desktop")
        self.assertEqual(tts.pick_voice("Other Ru|ru-RU\nZira|en-US", "Missing"), "Other Ru")
        self.assertIsNone(tts.pick_voice("Zira|en-US", "Missing"))
        self.assertIsNone(tts.pick_voice("", "x"))

    def test_choose_provider_order(self):
        c = tts.choose_provider
        self.assertEqual(c("auto", "prod", True, True), "elevenlabs")
        self.assertEqual(c("auto", "prod", False, True), "sapi")
        self.assertEqual(c("auto", "prod", False, False), "tone")
        self.assertEqual(c("auto", "demo", True, True), "sapi")  # demo never uses the paid service
        self.assertEqual(c("auto", "demo", True, False), "tone")
        self.assertEqual(c("sapi", "demo", False, False), "tone")  # no SAPI -> placeholder
        with self.assertRaises(ValueError):
            c("nope", "demo", False, False)

    def test_trim_silence(self):
        import numpy as np
        d = np.concatenate([np.zeros(1000), 0.5 * np.ones(200), np.zeros(1000)])
        out = audio.trim_silence(d, sr=1000, thr=0.01, keep=0.05)
        self.assertEqual(len(out), 200 + 2 * 50)
        self.assertEqual(len(audio.trim_silence(np.zeros(10))), 10)

    def test_normalize_peak(self):
        import numpy as np
        out = audio.normalize_peak(np.array([0.0, -0.2, 0.1]), 0.8)
        self.assertAlmostEqual(abs(out).max(), 0.8)
        self.assertEqual(audio.normalize_peak(np.zeros(3)).tolist(), [0, 0, 0])

    @unittest.skipUnless(tts.sapi_voice({}) is not None, "no Windows speech voice")
    def test_sapi_real_clip(self):
        import tempfile
        from pathlib import Path
        s = parse_script({"title": "T", "speakers": {"a": {"pitch": 210}},
                          "scenes": [{"bg": "street", "lines": [{"speaker": "a", "text": "Привет, мир."}]}]})
        clips = tts.SapiTTS({}, tts.sapi_voice({})).synthesize(s.lines, s.speakers, Path(tempfile.mkdtemp()))
        self.assertGreater(clips[0].duration, 0.4)
        self.assertLess(clips[0].duration, 4.0)

    def test_unknown_provider(self):
        cfg = config.load_config()
        cfg["tts"]["provider"] = "nope"
        with self.assertRaises(ValueError):
            tts.get_provider(cfg)


class AssembleTests(unittest.TestCase):
    def test_mix_rule(self):
        f = assemble.build_filter(60.0)
        self.assertIn("amix=inputs=2:normalize=0", f)
        self.assertIn("alimiter", f)
        for banned in ("loudnorm", "dynaudnorm", "sidechaincompress"):
            self.assertNotIn(banned, f)
        self.assertIn("afade=t=out:st=58.80", f)

    def test_cmd(self):
        from pathlib import Path
        cmd = assemble.build_cmd(720, 1280, 24, Path("v.wav"), Path("m.wav"), Path("o.mp4"), 10.0, 30)
        self.assertIn("720x1280", cmd)
        self.assertEqual(cmd[cmd.index("-crf") + 1], "30")
        self.assertEqual(cmd[-1], "o.mp4")


class ThumbnailTests(unittest.TestCase):
    def test_split_title(self):
        self.assertEqual(thumbnail.split_title("курьер-робот потерял посылку", 14),
                         ["КУРЬЕР-РОБОТ", "ПОТЕРЯЛ", "ПОСЫЛКУ"])
        many = thumbnail.split_title("а б в г д е ж з и к", 3, 3)
        self.assertEqual(len(many), 3)

    def test_fit_size(self):
        measure = lambda s, size: len(s) * size  # noqa: E731
        self.assertEqual(thumbnail.fit_size("abcd", 100, 60, measure, step=4), 24)
        self.assertEqual(thumbnail.fit_size("abcd", 400, 60, measure), 60)

    def test_pick_moment(self):
        tl = SimpleNamespace(total=20.0, lines=[SimpleNamespace(emotion="calm", start=0, end=2),
                                                SimpleNamespace(emotion="surprised", start=4, end=6)])
        self.assertEqual(thumbnail.pick_moment(tl), 5.0)
        tl.lines = tl.lines[:1]
        self.assertEqual(thumbnail.pick_moment(tl), 10.0)


class UploadTests(unittest.TestCase):
    def setUp(self):
        self.script = parse_script({"title": "T" * 120, "speakers": {"a": {}}, "tags": ["x"],
                                    "scenes": [{"bg": "street", "lines": [{"speaker": "a", "text": "hi"}]}]})
        self.cfg = config.load_config()

    def test_metadata(self):
        m = upload.build_metadata(self.script, self.cfg)
        self.assertEqual(len(m["snippet"]["title"]), 100)
        self.assertEqual(m["status"]["privacyStatus"], "private")
        self.assertTrue(m["status"]["containsSyntheticMedia"])
        self.assertIn("shorts", m["snippet"]["tags"])

    def test_dry_run_masks_token(self):
        from pathlib import Path
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as fh:
            fh.write(b"0" * 123)
        try:
            res = upload.run(self.script, self.cfg, Path(fh.name))
        finally:
            Path(fh.name).unlink()
        self.assertTrue(res["dry_run"])
        self.assertEqual(res["request"]["headers"]["X-Upload-Content-Length"], "123")
        self.assertEqual(res["request"]["headers"]["Authorization"], "Bearer <redacted>")
        json.dumps(res)

    def test_mask(self):
        r = upload.build_init_request({}, 1, "SECRET")
        self.assertNotIn("SECRET", json.dumps(upload.mask(r)))


if __name__ == "__main__":
    unittest.main()
