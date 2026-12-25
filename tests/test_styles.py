import io
import unittest
from datetime import datetime, timedelta
from unittest import mock

from PIL import Image

from powder import __main__ as bot
from powder import card, chats, draw, rules, styles, texts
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

    def test_every_picture_in_both_themes(self):
        self.assertEqual(*(set(draw.THEMES[t]) for t in ("dark", "light")))
        self.addCleanup(draw.use, "dark")
        result = self.go()
        chart = io.BytesIO()
        Image.new("RGB", (4, 4), "white").save(chart, "PNG")
        result["meteogram"] = ("", chart.getvalue())
        with mock.patch.object(bot, "FAR_MAP_CM", 0):
            for theme, bright in (("light", True), ("dark", False), ("light", True)):       # changing back must not mix them up
                items = bot.daily(result, "d", theme)
                self.assertEqual(len(items), 3)
                for item in items:
                    corner = Image.open(io.BytesIO(item["photo"][1])).convert("L").getpixel((1, 1))
                    self.assertEqual(corner > 128, bright)

    def test_choice(self):
        chat, other = chats.new(), chats.new()
        for words in ([], ["x"]):
            self.assertIn("/wersja d", styles.choose(words, chat))
        styles.choose(["B"], chat)
        self.assertEqual((chat["style"], other["style"]), ("b", "d"))


if __name__ == "__main__":
    unittest.main()
