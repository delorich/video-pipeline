import unittest

import _bootstrap  # noqa: F401
from vpipe import timing


class TimingTests(unittest.TestCase):
    def test_syllables(self):
        self.assertEqual(timing.syllables("робот"), 2)
        self.assertEqual(timing.syllables("в"), 1)  # at least one
        self.assertEqual(timing.syllables("Hello"), 2)

    def test_pause_after(self):
        self.assertEqual(timing.pause_after("привет,"), timing.PAUSES[","])
        self.assertEqual(timing.pause_after("стоп."), timing.PAUSES["."])
        self.assertEqual(timing.pause_after("ну..."), timing.PAUSES["…"])
        self.assertEqual(timing.pause_after("слово"), 0.0)
        self.assertEqual(timing.pause_after("«да!»"), timing.PAUSES["!"])

    def test_spoken_duration_adds_up(self):
        d = timing.spoken_duration("раз два.")
        self.assertAlmostEqual(d, 0.17 * (timing.syllables("раз") + timing.syllables("два.")) + 0.30)

    def test_word_timings_fill_span_and_are_monotonic(self):
        words = "Меня зовут Зип.".split()
        out = timing.word_timings(words, 2.0, 4.5)
        self.assertAlmostEqual(out[0][1], 2.0)
        self.assertAlmostEqual(out[-1][2], 4.5)
        for (_, a, b), (_, a2, _) in zip(out, out[1:]):
            self.assertLess(a, b)
            self.assertAlmostEqual(b, a2)
        self.assertEqual(timing.word_timings([], 0, 1), [])

    def test_build_spans(self):
        spans, total = timing.build_spans([1.0, 2.0], gap=0.5, lead=0.5, tail=1.0)
        self.assertEqual((spans[0].start, spans[0].end), (0.5, 1.5))
        self.assertEqual((spans[1].start, spans[1].end), (2.0, 4.0))
        self.assertEqual(total, 5.0)

    def test_scene_gap(self):
        spans, _ = timing.build_spans([1.0, 1.0], gap=0.5, lead=0, tail=0, scene_starts=frozenset({1}), scene_gap=0.3)
        self.assertAlmostEqual(spans[1].start, 1.8)

    def test_wrap_words(self):
        self.assertEqual(timing.wrap_words("aa bb cc".split(), 5), ["aa bb", "cc"])
        self.assertEqual(timing.wrap_words(["длинноеслово"], 4), ["длинноеслово"])
        self.assertEqual(timing.wrap_words([], 10), [])

    def test_split_subtitles_limits_and_order(self):
        text = "Меня зовут Зип. Я курьер-робот, и за три года я не потерял ни одной посылки."
        timed = timing.word_timings(text.split(), 0, 10)
        chunks = timing.split_subtitles(timed, max_chars=22, max_lines=2)
        self.assertGreater(len(chunks), 1)
        flat = [w for c in chunks for w, _, _ in c.words]
        self.assertEqual(flat, text.split())
        for c in chunks:
            self.assertLessEqual(len(c.lines), 2)
            for line in c.lines:
                self.assertLessEqual(len(line), 22)
            self.assertLess(c.start, c.end)
        starts = [c.start for c in chunks]
        self.assertEqual(starts, sorted(starts))

    def test_sentence_end_breaks_chunk(self):
        timed = timing.word_timings("Раз два. Три четыре.".split(), 0, 2)
        self.assertEqual(len(timing.split_subtitles(timed)), 2)

    def test_srt(self):
        c = timing.Chunk(1.5, 62.25, ["a", "b"], [])
        self.assertEqual(timing.to_srt([c]), "1\n00:00:01,500 --> 00:01:02,250\na\nb\n")

    def test_split_even_prefers_2_to_3_seconds(self):
        for dur in (2.0, 2.6, 3.0, 4.0, 5.0, 6.2, 7.9, 9.0):
            shots = timing.split_even(0, dur)
            for a, b in shots:
                self.assertGreaterEqual(b - a, 2.0 - 1e-9, dur)
                self.assertLessEqual(b - a, 3.0 + 1e-9, dur)
        self.assertEqual(timing.split_even(1, 1), [])

    def test_plan_shots_tile_whole_video(self):
        spans, total = timing.build_spans([3.0, 5.5, 2.2, 4.0])
        shots = timing.plan_shots(spans, total)
        self.assertEqual(shots[0].t0, 0.0)
        self.assertAlmostEqual(shots[-1].t1, total)
        for a, b in zip(shots, shots[1:]):
            self.assertAlmostEqual(a.t1, b.t0)
            self.assertNotEqual(a.cam, b.cam)
        self.assertEqual({s.line for s in shots}, {0, 1, 2, 3})


if __name__ == "__main__":
    unittest.main()
