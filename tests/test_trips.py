import json
import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from powder import __main__ as bot
from powder import message, rules, sources, texts, trips, vacation

TODAY = date(2026, 12, 25)
CONFIG = json.loads((bot.ROOT / "spots.json").read_text())
SPOTS = CONFIG["spots"]


def run(mm, cloud=0, hours=600, temp=-5, wind=30):
    """One scenario with the same weather all the time."""
    times = [rules.at6(TODAY) - timedelta(days=2, hours=6) + timedelta(hours=i) for i in range(hours)]
    return {"precipitation": {t: mm for t in times}, "temperature_2m": {t: temp for t in times},
            "cloud_cover": {t: cloud for t in times}, "wind": {t: wind for t in times}}


class Trips(unittest.TestCase):
    def setUp(self):
        self.addCleanup(texts.use, "en")
        texts.use("en")
        self.trips = []

    def test_dates(self):
        for text, expected in {
                "06.01-10.01": (date(2027, 1, 6), date(2027, 1, 10)), "6-10.01": (date(2027, 1, 6), date(2027, 1, 10)),
                "28.12 - 02.01": (date(2026, 12, 28), date(2027, 1, 2)), "24.12-26.12": (date(2026, 12, 24), date(2026, 12, 26)),
                "06.01.2027–10.01.2027": (date(2027, 1, 6), date(2027, 1, 10)), "30.12.2026-02.01": (date(2026, 12, 30), date(2027, 1, 2))}.items():
            self.assertEqual(trips.parse_dates(text, TODAY), expected, text)
        for bad in ("10.01-06.01", "31.02-01.03", "01.01.2020-05.01.2020", "1.1-28.2", "abc", "06.01"):
            with self.assertRaises(trips.TripError, msg=bad):
                trips.parse_dates(bad, TODAY)

    def test_places(self):
        self.assertEqual(trips.find_place("Chopok", SPOTS)["danger"], "SK-05")
        self.assertEqual(trips.find_place("jasna", SPOTS)["name"], "Chopok")
        self.assertEqual(trips.find_place("mala fatra", SPOTS)["danger"], "SK-07")
        self.assertEqual(trips.find_place("chopok 1500m", SPOTS)["top"], 1500)
        with mock.patch.object(sources, "geocode", return_value={"name": "Zermatt", "latitude": 46, "longitude": 7.7, "elevation": 1608.0}):
            self.assertEqual(trips.find_place("zermatt 2800m", SPOTS)["top"], 2800)
        with mock.patch.object(sources, "geocode", return_value=None), self.assertRaises(trips.TripError):
            trips.find_place("nowhere", SPOTS)

    def test_commands(self):
        def ask(text):
            return trips.command(text, SPOTS, TODAY, self.trips)
        self.assertIn("Chopok, Wed 6 Jan – Sun 10 Jan", ask("/wyjazd chopok 06.01-10.01"))
        ask("/wyjazd@powder_bot Chopok 06.01-10.01")
        self.assertEqual(len(self.trips), 1)
        self.assertIn("Chopok", ask("/wyjazdy"))
        self.assertIn("can't read", ask("/wyjazd chopok 10.01-06.01"))
        self.assertIn("/wyjazd zermatt", ask("/wyjazd"))
        self.assertIsNone(ask("hej, ale puch"))
        self.assertIn("No such", ask("/usun"))
        self.assertIn("Removed", ask("/usuń chopok"))
        self.assertEqual(self.trips, [])

    def test_report(self):
        trip = trips.add("chopok 28.12-30.12", SPOTS, TODAY, self.trips)
        found = trips.outlook(trip, [run(0.5, 0, 500), run(0, 0, 500), run(0.5, 100, 500), run(0, 100, 24 * 6 + 6)], TODAY)
        self.assertEqual([d["day"].day for d in found["days"] if not d["trip"]], [25, 26, 27])       # and the days before it
        found["days"] = [d for d in found["days"] if d["trip"]]
        self.assertEqual([d["day"].day for d in found["days"]], [28, 29, 30])
        self.assertEqual([d["runs"] for d in found["days"]], [4, 3, 3])
        self.assertEqual(found["days"][0]["best"], 0.25)
        self.assertAlmostEqual(found["chance"], 2 / 3)      # the fourth run ends before the trip does
        text = message.my_trip(trip, found, {"level": 2, "problems": []}, TODAY)
        self.assertIn("in 3 days", text)
        self.assertIn("67%", text)
        self.assertNotIn("trend", text)

    def test_how_often_it_came_true(self):
        self.assertEqual([rules.came_true(n) for n in (0, 2, 3, 7, 8)], [.70, .70, .57, .38, None])

    def test_too_far(self):
        trips.add("chopok 01.03-05.03", SPOTS, TODAY, self.trips)
        with mock.patch.object(sources, "trip_members") as fetch:
            report = bot.trip_reports(self.trips, TODAY, {})
            fetch.assert_not_called()
        self.assertIn("forecast from", report[0]["text"])
        self.assertIn(texts.day_name(date(2027, 3, 1) - timedelta(days=trips.REACH)), report[0]["text"])
        self.assertEqual(bot.trip_reports(self.trips, date(2027, 3, 6), {}), [])

    def test_trouble_with_a_trip_stays_in_the_private_message(self):
        trips.add("chopok 28.12-30.12", SPOTS, TODAY, self.trips)
        with mock.patch.object(sources, "trip_members", side_effect=sources.SourceError("trip forecast: HTTP 500")):
            self.assertIn("HTTP 500", bot.trip_reports(self.trips, TODAY, {})[0]["text"])

    def test_far_trips_come_every_third_day(self):
        trips.add("chopok 06.01-10.01", SPOTS, TODAY, self.trips)
        with mock.patch.object(sources, "trip_members", return_value=[]):
            sent = [TODAY + timedelta(days=i) for i in range(12) if bot.trip_reports(self.trips, TODAY + timedelta(days=i), {}, every_day=False)]
        self.assertEqual([(date(2027, 1, 6) - d).days for d in sent], [12, 9, 7, 6, 5, 4, 3, 2, 1])

    def test_pictures_in_every_situation(self):
        for start, end, level in (("28.12", "30.12", 3), ("25.12", "25.12", 5), ("06.01", "10.01", None), ("26.12", "15.01", None), ("12.01", "20.01", None)):
            trip = trips.add(f"chopok {start}-{end}", SPOTS, TODAY, [])
            members = [run(0.02), run(0.3, 100, temp=3), run(3, 60, 24 * 17, wind=90)]
            for theme in ("dark", "light"):
                with mock.patch.object(sources, "trip_members", return_value=members), mock.patch("sys.stderr"):
                    report = bot.trip_reports([trip], TODAY, {"SK-05": {"level": level, "problems": []}} if level else {}, theme=theme)
                self.assertTrue(report[0]["photo"][1].startswith(b"\xff\xd8"), start)
                self.assertIn("Chopok", report[0]["instead"])

    def test_chart_of_the_place_once_a_day_in_the_last_week(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        near, far = (trips.add(f"chopok {d}", SPOTS, TODAY, []) for d in ("31.12-02.01", "01.01-02.01"))
        with mock.patch.object(bot, "CHARTS", Path(folder.name) / "charts"), mock.patch.object(bot, "EXTRA", Path(folder.name) / "extra.json"), \
                mock.patch.object(bot, "LOG", Path(folder.name) / "log"), mock.patch.dict(os.environ, {"METEOBLUE_API_KEY": "k"}), \
                mock.patch.object(sources, "trip_members", return_value=[run(1)]), mock.patch.object(sources, "meteoblue_chart", return_value=b"PNG") as buy, mock.patch("sys.stderr"):
            self.assertEqual(len(bot.trip_reports([near], TODAY, {})), 1)           # not allowed to spend
            self.assertEqual(len(bot.trip_reports([far], TODAY, {}, buy=True)), 1)  # too early
            self.assertEqual(buy.call_count, 0)
            for _ in range(2):
                self.assertEqual(bot.trip_reports([near], TODAY, {}, buy=True)[1]["photo"][1], b"PNG")
            self.assertEqual((buy.call_count, bot.extra_credits()), (1, {str(TODAY): bot.CHART_CREDITS}))
            other = trips.add("arlberg 27.12-28.12", SPOTS, TODAY, [])
            bot.note_extra(TODAY, bot.CREDITS_PER_DAY)
            self.assertIn("credit limit", bot.trip_reports([other], TODAY, {}, buy=True)[-1]["text"])
            self.assertEqual(buy.call_count, 1)


class Holiday(unittest.TestCase):
    def setUp(self):
        self.addCleanup(texts.use, "en")
        texts.use("en")
        self.addCleanup(bot._compared.clear)

    def rows(self, thin=(), danger=None, **members):
        places = [{"id": "near", "hours": 2}, {"id": "near2", "hours": 3}, {"id": "far", "hours": 9}]
        days = vacation.days_of(TODAY + timedelta(days=3), TODAY + timedelta(days=6), TODAY)
        return vacation.compare(places, members, days, thin, danger)

    def test_what_counts_as_a_powder_day(self):
        days = vacation.days_of(TODAY, TODAY + timedelta(days=3), TODAY)
        for scenario, expected in ((run(.5), 4), (run(.1), 0), (run(.5, wind=60), 0), (run(.5, temp=2), 0)):
            self.assertEqual(vacation.look([scenario], days)["powder"], expected)
        found = vacation.look([run(.5), run(0, 100), run(.5, hours=60)], days)     # the third ends early and does not count
        self.assertEqual((found["powder"], found["chances"], found["sun"]), (2, [.5] * 4, .5))
        self.assertIsNone(vacation.look([], days))

    def test_far_only_when_clearly_better(self):
        snow, dry = [run(.5)], [run(0)]
        go, other = vacation.advise(self.rows(near=snow, far=snow))
        self.assertEqual((go["spot"]["id"], other["spot"]["id"]), ("near", "far"))
        go, other = vacation.advise(self.rows(near=dry, far=snow))
        self.assertEqual((go["spot"]["id"], other["spot"]["id"]), ("far", "near"))
        go, _ = vacation.advise(self.rows(near=snow, near2=dry, far=dry, thin={"near"}))
        self.assertNotEqual(go["spot"]["id"], "near")                               # nothing to ski on
        go, _ = vacation.advise(self.rows(near=snow, far=dry, danger={"near": 4}))
        self.assertEqual(go["spot"]["id"], "far")
        self.assertEqual(vacation.advise([]), (None, None))

    def test_one_holiday_a_chat(self):
        saved = [{"name": "Chopok", "from": "2027-01-06", "to": "2027-01-10"}]
        for dates in ("02.01-08.01", "01.02-05.02"):
            self.assertIn("Saved: Holiday", trips.command(f"/urlop {dates}", SPOTS, TODAY, saved))
        self.assertEqual([t["name"] for t in saved], ["Chopok", "Holiday"])
        self.assertIn("Holiday, Mon 1 Feb", trips.command("/urlop", SPOTS, TODAY, saved))
        self.assertIn("Removed", trips.command("/usun holiday", SPOTS, TODAY, saved))
        self.assertEqual(trips.command("/urlop", SPOTS, TODAY, saved), "/urlop 06.02-10.02")

    def test_report(self):
        places = SPOTS + CONFIG["vacation"]
        for snow in (.5, 0):
            for dates in ("25.12-25.12", "02.01-08.01", "01.01-20.01"):
                bot._compared[TODAY] = places, {p["id"]: [run(snow if p["id"] == "chamonix" else .02, hours=17 * 24)] for p in places}, {"turbacz"}
                trip = trips.add_holiday(dates, TODAY, [])
                for theme in ("dark", "light"):
                    with mock.patch("sys.stderr"):
                        report = bot.trip_reports([trip], TODAY, {"PL-12": {"level": 4, "problems": []}}, theme=theme)
                    self.assertTrue(report[0]["photo"][1].startswith(b"\xff\xd8"))
                    self.assertEqual("<b>Chamonix</b>" in report[0]["instead"], bool(snow))

    def test_too_far(self):
        with mock.patch.object(bot, "all_places") as fetch:
            self.assertIn("Comparison from Mon 18 Jan", bot.trip_reports([trips.add_holiday("01.02-05.02", TODAY, [])], TODAY, {})[0]["text"])
            fetch.assert_not_called()

    def test_the_big_reply_is_used_again(self):
        hours = ["2026-12-25T00:00", "2026-12-25T01:00"]
        reply = {"hourly": {"time": hours, **{f"{v}{m}": [1, 2] for m in ("", "_member01") for v in
                            ("precipitation", "temperature_2m", "cloud_cover", "wind_speed_850hPa", "wind_speed_700hPa")}}}
        places = CONFIG["vacation"][:2]
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sources, "fetch_json", return_value=([reply, reply], {})) as fetch:
            saved = Path(folder) / "new" / "places.json.gz"
            first = sources.many_members(places, saved)
            self.assertEqual(sources.many_members(places, saved), first)
            self.assertEqual((fetch.call_count, len(first["obertauern"])), (1, 2))
            saved.write_bytes(b"broken")
            sources.many_members(places, saved)
            self.assertEqual(fetch.call_count, 2)


if __name__ == "__main__":
    unittest.main()
