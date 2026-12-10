import json
import unittest

import _bootstrap
from vpipe import config
from vpipe.script import load_script, parse_script
from vpipe.timeline import build_timeline

DEMO = _bootstrap.ROOT / "demo" / "script.json"


def mini(**over):
    d = {"title": "T", "speakers": {"a": {"pitch": 100}},
         "scenes": [{"bg": "street", "lines": [{"speaker": "a", "text": "Раз два три."}]},
                    {"bg": "door", "lines": [{"speaker": "a", "text": "Четыре пять."}]}]}
    d.update(over)
    return d


class ScriptTests(unittest.TestCase):
    def test_demo_script_loads(self):
        s = load_script(DEMO)
        self.assertEqual(len(s.lines), 15)
        self.assertEqual([ln.index for ln in s.lines], list(range(15)))

    def test_errors(self):
        for bad in ({"scenes": []}, mini(speakers={})):
            with self.assertRaises(ValueError):
                parse_script(bad)
        d = mini()
        d["scenes"][0]["bg"] = "moon"
        with self.assertRaises(ValueError):
            parse_script(d)
        d = mini()
        d["scenes"][0]["lines"][0]["speaker"] = "zzz"
        with self.assertRaises(ValueError):
            parse_script(d)
        d = mini()
        d["scenes"][0]["lines"][0]["show"] = ["ufo"]
        with self.assertRaises(ValueError):
            parse_script(d)

    def test_timeline(self):
        s = parse_script(mini())
        tl = build_timeline(s, [2.0, 1.5])
        self.assertEqual(len(tl.lines), 2)
        self.assertGreater(tl.lines[1].start, tl.lines[0].end)
        self.assertGreater(tl.total, tl.lines[1].end)
        self.assertEqual(tl.lines[0].words[0][1], tl.lines[0].start)
        with self.assertRaises(ValueError):
            build_timeline(s, [1.0])

    def test_real_word_times_are_offset_to_line_start(self):
        s = parse_script(mini())
        tl = build_timeline(s, [2.0, 1.5], [[("Раз", 0.0, 0.5)], None])
        self.assertAlmostEqual(tl.lines[0].words[0][1], tl.lines[0].start)
        self.assertAlmostEqual(tl.lines[0].words[0][2], tl.lines[0].start + 0.5)


class ConfigTests(unittest.TestCase):
    def test_demo_forces_offline(self):
        cfg = config.load_config(_bootstrap.ROOT / "config.example.json")
        self.assertEqual(cfg["mode"], "demo")
        self.assertTrue(cfg["upload"]["dry_run"])

    def test_merge_does_not_mutate(self):
        base = {"a": {"b": 1}}
        out = config.deep_merge(base, {"a": {"c": 2}})
        self.assertEqual(out, {"a": {"b": 1, "c": 2}})
        self.assertEqual(base, {"a": {"b": 1}})

    def test_bad_mode(self):
        p = _bootstrap.ROOT / "tests" / "_bad.json"
        p.write_text(json.dumps({"mode": "x"}), encoding="utf-8")
        try:
            with self.assertRaises(ValueError):
                config.load_config(p)
        finally:
            p.unlink()


if __name__ == "__main__":
    unittest.main()
