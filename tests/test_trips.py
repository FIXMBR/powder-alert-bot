import json
import unittest
from datetime import date, timedelta
from unittest import mock

from powder import __main__ as bot
from powder import message, rules, sources, texts, trips

TODAY = date(2026, 12, 25)
SPOTS = json.loads((bot.ROOT / "spots.json").read_text())["spots"]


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
        def run(mm, cloud, hours):
            times = [rules.at6(TODAY) - timedelta(days=2) + timedelta(hours=i) for i in range(hours)]
            return {"precipitation": {t: mm for t in times}, "temperature_2m": {t: -5 for t in times},
                    "cloud_cover": {t: cloud for t in times}, "wind": {t: 30 for t in times}}
        found = trips.outlook(trip, [run(0.5, 0, 500), run(0, 0, 500), run(0.5, 100, 500), run(0, 100, 24 * 6)], TODAY)
        self.assertEqual([d["day"].day for d in found["days"]], [28, 29, 30])
        self.assertEqual([d["runs"] for d in found["days"]], [4, 3, 3])
        self.assertEqual(found["days"][0]["best"], 0.25)
        self.assertAlmostEqual(found["chance"], 2 / 3)      # the fourth run ends before the trip does
        text = message.my_trip(trip, found, {"level": 2, "problems": []}, TODAY)
        self.assertIn("in 3 days", text)
        self.assertIn("67%", text)
        self.assertNotIn("trend", text)

    def test_too_far(self):
        trips.add("chopok 01.03-05.03", SPOTS, TODAY, self.trips)
        with mock.patch.object(sources, "trip_members") as fetch:
            report = bot.trip_reports(self.trips, TODAY, {})
            fetch.assert_not_called()
        self.assertIn("forecast from", report[0])
        self.assertIn(texts.day_name(date(2027, 3, 1) - timedelta(days=trips.REACH)), report[0])
        self.assertEqual(bot.trip_reports(self.trips, date(2027, 3, 6), {}), [])

    def test_trouble_with_a_trip_stays_in_the_private_message(self):
        trips.add("chopok 28.12-30.12", SPOTS, TODAY, self.trips)
        with mock.patch.object(sources, "trip_members", side_effect=sources.SourceError("trip forecast: HTTP 500")):
            self.assertIn("HTTP 500", bot.trip_reports(self.trips, TODAY, {})[0])

    def test_far_trips_come_every_third_day(self):
        trips.add("chopok 06.01-10.01", SPOTS, TODAY, self.trips)
        with mock.patch.object(sources, "trip_members", return_value=[]):
            sent = [TODAY + timedelta(days=i) for i in range(12) if bot.trip_reports(self.trips, TODAY + timedelta(days=i), {}, every_day=False)]
        self.assertEqual([(date(2027, 1, 6) - d).days for d in sent], [12, 9, 7, 6, 5, 4, 3, 2, 1])


if __name__ == "__main__":
    unittest.main()
