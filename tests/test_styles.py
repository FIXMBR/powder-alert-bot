import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from powder import card, draw, rules, styles, texts
from powder import map as snow_map
from tests import test_rules
from tests.test_rules import TODAY

class OldSnow(unittest.TestCase):
    def test_thaw_and_gale(self):
        start = datetime(TODAY.year, TODAY.month, TODAY.day) - timedelta(days=6)
        hours = [start + timedelta(hours=i) for i in range(6 * 24)]
        temp = {t: 3.0 if t.date() == TODAY - timedelta(days=4) else -5.0 for t in hours}
        wind = {t: 60.0 if t.date() == TODAY - timedelta(days=2) else 20.0 for t in hours}
        found = rules.snow_story(wind, temp, TODAY)
        self.assertEqual(found, {"thaw": [TODAY - timedelta(days=4)], "storm": [TODAY - timedelta(days=2)]})
        self.assertEqual(rules.snow_story({}, {}, TODAY), {"thaw": [], "storm": []})


class Styles(unittest.TestCase):
    """The same made-up storm in every style, and every style with sources missing."""
    go, language, gauge = test_rules.WholeRun.go, "en", ({}, {})

    def test_every_state_in_english(self):
        self.every_style_in_every_state("en")

    def test_every_state_in_polish(self):
        self.every_style_in_every_state("pl")

    def every_style_in_every_state(self, language):
        self.addCleanup(texts.use, "en")
        for self.language in (language,):
            for name, state in {"storm": {"danger": 3}, "wait": {"danger": 4}, "quiet": {"mm": 0}, "broken": {"broken": True}, "epic": {"mm": 2, "wind": 10}}.items():
                facts = self.go(**state)["facts"]
                for letter in styles.STYLES:
                    with self.subTest(language=self.language, state=name, letter=letter):
                        item, = styles.report(letter, facts)
                        words, picture = item["photo"]
                        self.assertTrue(picture.startswith(b"\xff\xd8"))
                        self.assertEqual(bool(words), letter != "d")            # the poster needs no words under it
                        self.assertTrue(words or item["instead"])

    def test_no_pictures_no_problem(self):
        facts = self.go()["facts"]
        for letter in styles.STYLES:
            with mock.patch.object(card, "render", side_effect=ValueError), mock.patch.object(snow_map, "render", side_effect=OSError):
                item, = styles.report(letter, facts)
            self.assertIn("Kasprowy", item["text"])
        self.assertIn("Kasprowy", styles.report("a", facts | {"maps": None})[0]["text"])

    def test_poster_shows_what_used_to_be_under_it(self):
        facts = self.go()["facts"] | {"errors": ["TOPR: HTTP 500"]}
        seen, real = [], draw.Canvas.text
        with mock.patch.object(draw.Canvas, "text", lambda c, x, y, words, *a, **k: seen.append(words) or real(c, x, y, words, *a, **k)):
            card.render(facts)
        self.assertIn("No data: TOPR", seen)

    def test_choice(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(styles, "FILE", Path(folder) / "settings.json"):
            self.assertEqual(styles.current(), "a")
            self.assertIn("/wersja d", styles.choose([]))
            self.assertIn("/wersja d", styles.choose(["x"]))
            styles.choose(["B"])
            self.assertEqual(styles.current(), "b")
            self.assertEqual(json.loads(styles.FILE.read_text()), {"style": "b"})


if __name__ == "__main__":
    unittest.main()
