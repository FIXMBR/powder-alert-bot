import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from powder import __main__ as bot
from powder import message, rules, sources, texts, trips

TODAY = date(2026, 12, 25)
SPOTS = json.loads((bot.ROOT / "spots.json").read_text())["spots"]


class Trips(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patch = mock.patch.object(trips, "FILE", Path(folder.name) / "trips.json")
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(texts.use, "en")
        texts.use("en")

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
        self.assertIn("Chopok, Wed 6 Jan – Sun 10 Jan", trips.command("/wyjazd chopok 06.01-10.01", SPOTS, TODAY))
        trips.command("/wyjazd@powder_bot Chopok 06.01-10.01", SPOTS, TODAY)
        self.assertEqual(len(trips.load()), 1)
        self.assertIn("Chopok", trips.command("/wyjazdy", SPOTS, TODAY))
        self.assertIn("can't read", trips.command("/wyjazd chopok 10.01-06.01", SPOTS, TODAY))
        self.assertIn("/wyjazd zermatt", trips.command("/wyjazd", SPOTS, TODAY))
        self.assertIsNone(trips.command("hej, ale puch", SPOTS, TODAY))
        self.assertIn("No such", trips.command("/usun", SPOTS, TODAY))
        self.assertIn("Removed", trips.command("/usuń chopok", SPOTS, TODAY))
        self.assertEqual(trips.load(), [])

    def test_report(self):
        trip = trips.add("chopok 28.12-30.12", SPOTS, TODAY)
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
        trips.add("chopok 01.03-05.03", SPOTS, TODAY)
        with mock.patch.object(sources, "trip_members") as fetch:
            report = bot.trip_reports(TODAY, {})
            fetch.assert_not_called()
        self.assertIn("forecast from", report[0])
        self.assertIn(texts.day_name(date(2027, 3, 1) - timedelta(days=trips.REACH)), report[0])
        self.assertEqual(bot.trip_reports(date(2027, 3, 6), {}), [])

    def test_trouble_with_a_trip_stays_in_the_private_message(self):
        trips.add("chopok 28.12-30.12", SPOTS, TODAY)
        with mock.patch.object(sources, "trip_members", side_effect=sources.SourceError("trip forecast: HTTP 500")):
            self.assertIn("HTTP 500", bot.trip_reports(TODAY, {})[0])

    def test_far_trips_come_every_third_day(self):
        trips.add("chopok 06.01-10.01", SPOTS, TODAY)
        with mock.patch.object(sources, "trip_members", return_value=[]):
            sent = [TODAY + timedelta(days=i) for i in range(12) if bot.trip_reports(TODAY + timedelta(days=i), {}, every_day=False)]
        self.assertEqual([(date(2027, 1, 6) - d).days for d in sent], [12, 9, 7, 6, 5, 4, 3, 2, 1])

    def test_only_the_owner_is_answered(self):
        updates = [{"update_id": 1, "message": {"chat": {"id": 7}, "text": "/wyjazd chopok 06.01-10.01"}},
                   {"update_id": 2, "message": {"chat": {"id": 666}, "text": "/wyjazd arlberg 06.01-10.01"}}, {"update_id": 3}]
        calls = []

        def telegram(token, method, fields=None, photo=None):
            calls.append((method, fields))
            return {"result": updates if method == "getUpdates" and "offset" not in fields else []}
        with mock.patch.object(sources, "telegram", telegram), mock.patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "7"}):
            bot.read_inbox(TODAY)
        self.assertEqual([t["name"] for t in trips.load()], ["Chopok"])
        self.assertEqual([m for m, _ in calls].count("sendMessage"), 1)
        self.assertEqual([f["offset"] for m, f in calls if m == "getUpdates" and "offset" in f], [2, 3, 4])


class Group(unittest.TestCase):
    def test_report_survives_a_failed_picture(self):
        def telegram(token, method, fields=None, photo=None):
            if photo:
                raise sources.SourceError("Telegram: HTTP 400")
            sent.append(fields["text"])
        sent = []
        with mock.patch.object(sources, "telegram", telegram), mock.patch("sys.stderr"), \
                mock.patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "7"}):
            bot.deliver({"photo": ("", b"x"), "instead": "DIGEST"})
            bot.deliver({"photo": ("CHART", b"x"), "quiet": True})
        self.assertEqual(sent, ["DIGEST"])

    def run_main(self, group, broken=(), owner=False):
        sent = []

        def telegram(token, method, fields=None, photo=None):
            if method.startswith("send"):
                if fields["chat_id"] in broken:
                    raise sources.SourceError("Telegram: HTTP 403")
                sent.append((fields["chat_id"], fields.get("text") or fields["caption"]))
            return {"result": []}
        result = {"facts": {"maps": None}, "alert": ("🚨", "ALERT"), "storms": ["STORM"], "meteogram": ("CHART", b"x"),
                  "owner_alerted": owner, "group_alerted": False, "my_trips": ["MY TRIP"], "entry": {"date": "2026-12-25"}, "log": []}
        self.enterContext(mock.patch.object(bot.styles, "report", return_value=[{"photo": ("DIGEST", b"x")}]))
        env = {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "7", "TELEGRAM_GROUP_ID": group}
        with mock.patch.object(sources, "telegram", telegram), mock.patch.object(bot, "run", return_value=result), \
                mock.patch.object(bot, "write_log"), mock.patch.object(bot, "load_env"), mock.patch.dict("os.environ", env), \
                mock.patch("sys.argv", ["powder"]), mock.patch("sys.stderr"):
            self.assertEqual(bot.main(), 0)
        texts.use("en")
        return [t for c, t in sent if c == "7"], [t for c, t in sent if c == "-100"]

    def test_group_gets_everything_but_my_trips(self):
        mine, group = self.run_main("-100")
        self.assertEqual(mine[-1], "MY TRIP")
        self.assertEqual(group, mine[:-1])
        self.assertNotIn("MY TRIP", group)

    def test_group_gets_the_alert_even_if_i_had_it_before(self):
        mine, group = self.run_main("-100", owner=True)
        self.assertNotIn("ALERT", mine)
        self.assertEqual(group[:2], ["🚨", "ALERT"])

    def test_no_group(self):
        self.assertEqual(self.run_main("")[1], [])

    def test_group_trouble_reaches_only_me(self):
        mine, group = self.run_main("-100", broken=("-100",))
        self.assertIn("403", mine[-1])
        self.assertEqual(group, [])

    def test_report_on_demand_goes_only_to_me(self):
        def ask(chat, broken=False, chart=None):
            sent = []

            def telegram(token, method, fields=None, photo=None):
                if method.startswith("send"):
                    sent.append((fields["chat_id"], fields.get("text") or fields["caption"]))
                return {"result": [{"update_id": 1, "message": {"chat": {"id": chat}, "text": "/raport@powder_bot"}}]
                        if "offset" not in (fields or {}) else []}
            result = {"facts": {"maps": None}, "alert": None, "storms": [], "meteogram": chart, "my_trips": ["MY TRIP"]}
            self.enterContext(mock.patch.object(bot.styles, "report", return_value=[{"text": "DIGEST"}]))
            work = mock.Mock(side_effect=sources.SourceError("Open-Meteo: HTTP 500")) if broken else mock.Mock(return_value=result)
            with mock.patch.object(sources, "telegram", telegram), mock.patch.object(bot, "run", work), \
                    mock.patch.object(bot, "write_log") as log, \
                    mock.patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "7", "TELEGRAM_GROUP_ID": "-100"}):
                bot.read_inbox(TODAY)
            texts.use("en")
            log.assert_not_called()
            return sent, work
        sent, work = ask(7)
        self.assertEqual({c for c, _ in sent}, {"7"})
        self.assertEqual([t for _, t in sent][-2:], ["DIGEST", "MY TRIP"])
        self.assertFalse(work.call_args.kwargs["compare"])        # nothing for the log
        self.assertEqual([t for _, t in ask(7, chart=("CHART", b"x"))[0]][-3:], ["DIGEST", "CHART", "MY TRIP"])
        self.assertEqual(ask(-100)[0], [])
        self.assertIn("HTTP 500", ask(7, broken=True)[0][-1][1])

    def test_commands_in_a_group_are_ignored(self):
        updates = [{"update_id": 1, "message": {"chat": {"id": -100, "type": "group"}, "from": {"id": 7}, "text": "/wyjazd chopok 06.01-10.01"}},
                   {"update_id": 2, "my_chat_member": {"chat": {"id": -100, "type": "supergroup", "title": "Ekipa"}, "new_chat_member": {"status": "member"}}}]
        sent = []

        def telegram(token, method, fields=None, photo=None):
            if method == "sendMessage":
                sent.append((fields["chat_id"], fields["text"]))
            return {"result": updates if "offset" not in (fields or {}) else []}
        with mock.patch.object(sources, "telegram", telegram), mock.patch.object(trips, "save") as save, \
                mock.patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "7", "TELEGRAM_GROUP_ID": "-100"}):
            bot.read_inbox(TODAY)
        texts.use("en")
        save.assert_not_called()
        self.assertEqual([c for c, _ in sent], ["7"])
        self.assertIn("-100", sent[0][1])


if __name__ == "__main__":
    unittest.main()
