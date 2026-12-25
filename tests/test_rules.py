import json
import os
import re
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

from powder import __main__ as bot
from powder import chats, message, rules, sources, texts

TODAY = date(2026, 1, 10)
KASPROWY = {"id": "kasprowy", "name": "Kasprowy", "top": 1987, "lat": 49.232, "lon": 19.982}


def forecast(mm=0.0, temp=-5.0, wind=20.0, hours=24 * 12, warm_from=None, models=rules.MODELS):
    start = rules.at6(TODAY) - timedelta(days=2)
    times = [start + timedelta(hours=i) for i in range(hours)]
    one = {"precipitation": {t: mm for t in times},
           "temperature_2m": {t: 5.0 if warm_from and t >= warm_from else temp for t in times},
           "wind_speed_10m": {t: wind / 3 for t in times},
           "wind_direction_800hPa": {t: 315.0 for t in times}, "cloud_cover": {t: 10 for t in times},
           "sunshine_duration": {t: 3600 for t in times}, "freezing_level_height": {t: 900 for t in times},
           "wind_speed_800hPa": {t: wind for t in times}, "wind_speed_850hPa": {t: wind for t in times}}
    return {m: one if m in models else {k: {} for k in one} for m in rules.MODELS}


class Fresh(unittest.TestCase):
    def test_measured_snow_replaces_the_model_for_the_past_day(self):
        fc = forecast(mm=0.5)       # 12 mm a day
        self.assertAlmostEqual(rules.expected_fresh(fc, TODAY, 1), 24 * 0.73)
        self.assertAlmostEqual(rules.expected_fresh(fc, TODAY, 1, measured_rise=2), 2 + 12 * 0.73)
        self.assertAlmostEqual(rules.expected_fresh(fc, TODAY, 2, measured_rise=2), 24 * 0.73)

    def test_rain_is_not_snow(self):
        self.assertEqual(rules.expected_fresh(forecast(mm=1, temp=3), TODAY, 1), 0)

    def test_missing_data_gives_no_answer(self):
        self.assertIsNone(rules.expected_fresh(forecast(hours=5), TODAY, 1))

    def test_thaw_tomorrow_is_not_cold(self):
        self.assertTrue(rules.stays_cold(forecast(), TODAY, 1))
        thaw = forecast(warm_from=rules.at6(TODAY) + timedelta(hours=20))
        self.assertFalse(rules.stays_cold(thaw, TODAY, 1))
        only_icon_warm = forecast()
        only_icon_warm["icon_seamless"] = thaw["icon_seamless"]
        self.assertTrue(rules.stays_cold(only_icon_warm, TODAY, 1))
        self.assertFalse(rules.stays_cold(forecast(temp=5, models=("icon_seamless",)), TODAY, 1))
        self.assertIsNone(rules.stays_cold(forecast(hours=10), TODAY, 1))


class Verdict(unittest.TestCase):
    def check(self, expected, fresh=20, cold=True, base=60, min_base=45, danger=2, ahead=1):
        self.assertEqual(rules.verdict(fresh, cold, base, min_base, danger, ahead), expected)

    def test_levels(self):
        self.check("loud", fresh=14)
        self.check("look", fresh=13.9)
        self.check(None, fresh=9.9)
        self.check("thaw", cold=False)
        self.check(None, cold=False, fresh=9)
        self.check(None, cold=None)
        self.check(None, cold=False, ahead=2)
        self.check("heads-up", ahead=2, fresh=12)
        self.check(None, ahead=3)

    def test_danger(self):
        self.check("loud", danger=3)
        self.check("wait", danger=4)
        self.check("wait", danger=4, fresh=11)
        self.check("loud", danger=None)
        self.check("wait", danger=4, base=None)          # the avalanche level comes before everything else
        self.check("wait", danger=4, cold=False)

    def test_thin_or_unknown_base_is_never_a_go(self):
        self.check("thin", base=20)
        self.check("thin", base=None)
        self.check("thin", base=None, min_base=None)


class Wind(unittest.TestCase):
    def test_the_two_top_alerts(self):
        def v(fresh, storm=None, day=None, base=60, danger=3):
            return rules.verdict(fresh, True, base, 45, danger, 1, storm, day)
        for args, expected in (((14, 20), "jackpot"), ((14, 20.1), "loud"), ((13.9, 5), "look"), ((40, 5), "jackpot"),
                               ((30, 30), "epic"), ((30, 30.1), "loud"), ((29.9, 25), "loud"),
                               ((30, None, 30), "epic"), ((30, None, 31), "loud"), ((14, None, 5), "loud"), ((30, None, None), "loud")):
            self.assertEqual(v(*args), expected, args)
        self.assertEqual(v(30, 5, danger=4), "wait")
        self.assertEqual(v(30, 5, base=20), "thin")

    def test_gauge(self):
        hours = [rules.at6(TODAY) - timedelta(hours=i) for i in range(24)]
        rain, cold = {h: 1.0 for h in hours}, {h: -2.0 for h in hours}
        self.assertAlmostEqual(rules.gauge_cm(rain, cold, TODAY), 24 * 0.73)
        self.assertAlmostEqual(rules.gauge_cm(rain, cold | {h: 3.0 for h in hours[:12]}, TODAY), 12 * 0.73)
        self.assertIsNone(rules.gauge_cm(rain, {h: -2.0 for h in hours[:20]}, TODAY))
        self.assertIsNone(rules.gauge_cm({}, {}, TODAY))

    def test_storm_wind_mixes_measured_and_forecast(self):
        fc = forecast(wind=30)                                  # surface 10 km/h, about 29.6 after correction
        measured = {rules.at6(TODAY) - timedelta(hours=i): 0.0 for i in range(24)}
        self.assertAlmostEqual(rules.storm_wind(fc, TODAY, {}), 29.57, places=1)
        self.assertAlmostEqual(rules.storm_wind(fc, TODAY, measured), 29.57 * 30 / 54, places=1)

    def test_directions(self):
        self.assertEqual([rules.compass(d) for d in (0, 44, 180, 350)], ["N", "NE", "S", "N"])
        self.assertAlmostEqual(rules.wind_direction(forecast(), rules.at6(TODAY), 24), 315)
        self.assertTrue(rules.is_halny(60, 190))
        self.assertFalse(rules.is_halny(60, 315))


class Excitement(unittest.TestCase):
    def test_levels(self):
        def title(*places):
            return message.excitement([{"days": {1: {"fresh": cm, "verdict": kind}}} for cm, kind in places])[1]
        for cm, kind, expected in ((14, "loud", "🚨 <b>POWDER</b>"), (19.9, "loud", "🚨 <b>POWDER</b>"), (20, "loud", "BIG POWDER"),
                                   (40, "loud", "BIG POWDER"), (30, "epic", "EPIC"), (14, "jackpot", "WITHOUT WIND")):
            self.assertIn(expected, title((cm, kind)))
        self.assertIn("EPIC", title((14, "jackpot"), (35, "epic")))         # equal in rank, the one with more snow names it
        self.assertIn("WITHOUT WIND", title((36, "jackpot"), (35, "epic"), (50, "loud")))


class Trips(unittest.TestCase):
    def test_needs_two_models(self):
        self.assertIsNotNone(rules.trip_storm(forecast(mm=1), TODAY))
        self.assertIsNone(rules.trip_storm(forecast(mm=1, models=("gfs_seamless",)), TODAY))
        self.assertIsNone(rules.trip_storm(forecast(mm=0.3), TODAY))


class Horizon(unittest.TestCase):
    def runs(self, *amounts):
        return [forecast(mm=a, hours=24 * 17)["icon_seamless"] for a in amounts]

    def test_chance_is_the_share_of_runs(self):
        found = rules.horizon(self.runs(1, 0, 0, 0), TODAY, 14, 48)
        self.assertEqual(found["chance"], 0.25)
        self.assertEqual(found["first"], TODAY + timedelta(days=4))

    def test_quiet_and_missing(self):
        self.assertEqual(rules.horizon(self.runs(0, 0), TODAY, 14, 48)["chance"], 0)
        self.assertIsNone(rules.horizon([], TODAY, 14, 48))
        spot = KASPROWY | {"group": "daily"}
        self.assertIsNone(message.later({"far": [(spot, {"chance": .2, "first": TODAY, "last": TODAY}), (spot, None)]}))
        self.assertIn("40%", message.later({"far": [(spot, {"chance": .4, "first": TODAY, "last": TODAY})]}))


class Weather(unittest.TestCase):
    def test_the_skiing_day(self):
        w = rules.weather(forecast(), TODAY, 1)
        self.assertEqual((w["low"], w["high"], w["sky"], w["sun_h"], w["zero_m"]), (-5, -5, "sunny", 9, 900))
        self.assertEqual(rules.weather(forecast(mm=1), TODAY, 1)["sky"], "snowfall")
        self.assertEqual(rules.weather(forecast(mm=1, temp=3), TODAY, 1)["sky"], "rain")
        self.assertIsNone(rules.weather(forecast(hours=60), TODAY, 3))


class Languages(unittest.TestCase):
    def tearDown(self):
        texts.use("en")

    def test_same_keys_and_same_blanks(self):
        en, pl = texts.LANGUAGES["en"], texts.LANGUAGES["pl"]
        self.assertEqual(set(en) - set(pl), set())
        for key, value in en.items():
            if isinstance(value, str):
                self.assertEqual(set(re.findall(r"{(\w+)}", value)), set(re.findall(r"{(\w+)}", pl[key])), key)

    def test_polish_names_and_days(self):
        texts.use("pl")
        self.assertEqual(texts.day_name(date(2026, 12, 25)), "pt 25 gru")
        self.assertEqual(texts.local({"name": "West Tatras", "name_pl": "Tatry Zachodnie"}), "Tatry Zachodnie")
        self.assertEqual(texts.local({"name": "Pilsko"}), "Pilsko")
        with self.assertRaises(ValueError):
            texts.use("xx")


class Season(unittest.TestCase):
    def test_tanap_window_crosses_new_year(self):
        spot = {"season": ["12-15", "04-15"]}
        days = {date(2026, 12, 14): False, date(2026, 12, 15): True, date(2027, 1, 1): True,
                date(2027, 4, 15): True, date(2027, 4, 16): False}
        for day, expected in days.items():
            self.assertEqual(rules.in_season(spot, day), expected, day)


class Sources(unittest.TestCase):
    def test_imgw_codes_are_not_centimetres(self):
        reply = {"snowCoverSize": [{"date": "2026-12-20T06:00:00Z", "value": 906.0},
                                   {"date": "2026-12-21T06:00:00Z", "value": 54.0}], "precip": []}
        with mock.patch.object(sources, "fetch_json", return_value=(reply, {})):
            self.assertEqual(sources.imgw_snow("x")[0], {date(2026, 12, 21): 54.0})

    def test_chart_with_wind_curves_or_the_plain_one(self):
        spot, asked = {"lat": 1, "lon": 2, "top": 3, "name": "x"}, []

        def fetch(name, url, **kw):
            asked.append(url.split("/")[-1].split("?")[0])
            if asked[-1] in refused:
                raise sources.SourceError("meteoblue chart: HTTP 403")
            return b"\x89PNG " + asked[-1].encode(), {}
        for refused, used in (((), "meteogram_extended"), (("meteogram_extended",), "meteogram_one")):
            with mock.patch.object(sources, "fetch", fetch):
                self.assertEqual(sources.meteoblue_chart(spot, "k"), b"\x89PNG " + used.encode())
        refused = sources.CHARTS
        with mock.patch.object(sources, "fetch", fetch), self.assertRaises(sources.SourceError):
            sources.meteoblue_chart(spot, "k")

    def test_czech_snow(self):
        def fetch(name, url, **kw):
            if "202601" in url:
                raise sources.SourceError("ČHMÚ snow: HTTP 404")
            return {"data": {"data": {"header": "STATION,ELEMENT,VTYPE,DT,VAL,FLAG,QUALITY", "values": [
                ["x", "SCE", "06:00", "2025-12-30T06:00:00Z", 9, "", 0], ["x", "T", "AVG", "2025-12-30T06:00:00Z", -4, "", 0], ["x", "SCE", "06:00", "2025-12-31T06:00:00Z", "", "", 0]]}}}, {}
        with mock.patch.object(sources, "fetch_json", fetch):
            self.assertEqual(sources.chmi_snow("x", date(2026, 1, 3)), {date(2025, 12, 30): 9.0})
            with self.assertRaises(sources.SourceError):
                sources.chmi_snow("x", date(2026, 1, 20))

    def test_eaws_backup_for_the_tatras(self):
        reply = {"maxDangerRatings": {"PL-12-01": 3, "PL-12-02": 2, "PL-12-01:am": 4, "PL-03": 1, "AT-06-10-02": 3}}
        with mock.patch.object(sources, "fetch_json", return_value=(reply, {})):
            found = sources.eaws(TODAY)
        self.assertEqual({k: found[k]["level"] for k in ("PL-12", "PL-03", "AT-06-10-02")}, {"PL-12": 3, "PL-03": 1, "AT-06-10-02": 3})

    def test_bulletin_times(self):
        self.assertEqual(sources._local("2026-12-25T20:00:00000"), datetime(2026, 12, 25, 20))
        self.assertEqual(sources._local("2026-12-25T23:00:00Z"), datetime(2026, 12, 26, 0))

    def test_errors_do_not_leak_the_key(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError("https://x/?apikey=SECRET")):
            with self.assertRaises(sources.SourceError) as caught:
                sources.fetch("meteoblue", "https://x/?apikey=SECRET", tries=1)
        self.assertNotIn("SECRET", str(caught.exception))
        self.assertIsNone(caught.exception.__cause__)


class WholeRun(unittest.TestCase):
    """One run with fake sources: a storm, a level 4 day, broken sources, and a credit limit."""

    language, gauge = "en", ({}, {})

    def go(self, danger=2, log=(), broken=False, key="k", wind=40.0, mm=0.4, depth=(80.0, 70.0), thaw=False, until=None, slovak=None, folder=None, compare=True):
        if folder is None:                          # never the real chart or the real credits
            with tempfile.TemporaryDirectory() as fresh:
                return self.go(danger, log, broken, key, wind, mm, depth, thaw, until, slovak, Path(fresh), compare)
        spots = json.loads((Path(bot.ROOT) / "spots.json").read_text())["spots"]
        depth = {TODAY: depth[0], TODAY - timedelta(days=1): depth[1]}
        fail = mock.Mock(side_effect=sources.SourceError("down"), __name__="fake")
        series = {"frozen_mm": forecast(mm=0.4)["icon_seamless"]["precipitation"],
                  "wind_kmh": forecast()["icon_seamless"]["wind_speed_10m"], "temp": forecast()["icon_seamless"]["temperature_2m"]}
        level = {"level": danger, "problems": ["wind slab"], "until": until}
        self.mb = mock.Mock(return_value=(series, 8000), __name__="meteoblue")
        fakes = {"open_meteo": mock.Mock(return_value={s["id"]: forecast(mm=mm, wind=wind, warm_from=rules.at6(TODAY) + timedelta(hours=20) if thaw else None) for s in spots}),
                 "imgw_snow": fail if broken else mock.Mock(return_value=(depth, {TODAY: 9.0})),
                 "imgw_gauge": fail if broken else mock.Mock(return_value=self.gauge),
                 "chmi_snow": fail if broken else mock.Mock(return_value=depth),
                 "imgw_hourly": fail if broken else mock.Mock(return_value=({}, {})),
                 "shmu_snow": fail if broken else mock.Mock(return_value={"11933": depth}),
                 "snow_grid": mock.Mock(return_value=[]),
                 "ensemble": fail if broken else mock.Mock(side_effect=lambda spots: {s["id"]: [forecast(mm=mm)["icon_seamless"]] * 4 for s in spots}),
                 "topr": fail if broken else mock.Mock(return_value={"PL-12": level}),
                 "slovak": fail if broken else mock.Mock(return_value={"SK-01": level, "SK-03": level | {"level": slovak or danger}}),
                 "eaws": fail if broken else mock.Mock(return_value={}),
                 "meteoblue": self.mb, "meteoblue_chart": mock.Mock(return_value=b"png", __name__="chart")}
        self.chart = fakes["meteoblue_chart"]
        with mock.patch.multiple(sources, **fakes), mock.patch.object(bot, "read_log", return_value=list(log)), \
                mock.patch.object(bot, "CHART", folder / "chart.png"), mock.patch.object(bot, "EXTRA", folder / "extra.json"), \
                mock.patch.dict("os.environ", {"METEOBLUE_API_KEY": key, "POWDER_LANGUAGE": self.language}):
            return bot.run(TODAY, True, compare=compare)

    def alert(self, r):
        return r["alert"][1] if r["alert"] else ""

    def line(self, r, place="Kasprowy"):
        return next(x for x in self.alert(r).split("\n") if f">{place}</a>" in x)

    def test_storm(self):
        r = self.go(danger=3)
        self.assertEqual(r["alert"][0], "🚨")
        self.assertIn('Avalanche today: <a href="https://lawiny.topr.pl/">Tatras PL</a> <b>3</b>', self.alert(r))
        self.assertTrue(r["meteogram"])
        self.assertLessEqual(r["entry"]["credits"], bot.CREDITS_PER_DAY)
        self.mb.assert_called_once()

    def test_jackpot(self):
        r = self.go(wind=12)
        self.assertIn("WITHOUT WIND", self.alert(r))
        self.assertEqual(r["alert"][0], "🚨💎🚨")
        r = self.go(wind=12, danger=4)
        self.assertNotIn("WITHOUT WIND", self.alert(r))      # the Tatras wait, places with a low or unknown level may go
        self.assertIn("WAIT", self.alert(r).split("\n")[0])
        self.assertIsNone(r["alert"][0])

    def test_big_snow_gets_its_own_emoji(self):
        self.assertEqual(self.go(mm=0.7)["alert"][0], "🚨🔥🚨")
        self.assertEqual(self.go(mm=2, wind=20)["alert"][0], "🚨🤯🚨")
        self.assertEqual(self.go(mm=2, wind=60)["alert"][0], "🚨🔥🚨")         # 30 cm in strong wind are not the top

    def test_polish(self):
        self.language = "pl"
        self.addCleanup(texts.use, "en")
        r = self.go(wind=12)
        everything = self.alert(r) + "".join(w(r["facts"]) for w in (message.tables, message.brief, message.story, message.under_poster))
        self.assertIn("PUCH BEZ WIATRU", everything)
        for english in ("POWDER", "avalanche", "Base", "Later", "West Tatras", " wind,"):
            self.assertNotIn(english, everything)

    def test_messages_stay_short(self):
        for mm in (0.4, 2):
            r = self.go(mm=mm, danger=3)
            plain = lambda text: re.sub("<[^>]*>", "", text)        # noqa: E731
            self.assertLess(len(plain(self.alert(r))), 600)
            self.assertLess(len(plain(message.tables(r["facts"]))), 1024)
            self.assertLess(len(plain(message.brief(r["facts"]))), 350)
            self.assertLess(len(plain(message.story(r["facts"]))), 450)
            self.assertLess(len(plain(message.under_poster(r["facts"]))), 200)

    def test_the_level_says_which_day_it_is_for(self):
        noon = datetime(TODAY.year, TODAY.month, TODAY.day, 20)
        for until, expected in ((None, "today"), (noon, "today"), (noon + timedelta(days=1), "tomorrow")):
            r = self.go(until=until)
            for text in (self.alert(r), message.tables(r["facts"]), message.brief(r["facts"]), message.story(r["facts"])):
                self.assertIn(f"Avalanche {expected}: ", text)

    def test_every_level_names_its_region(self):
        plain = lambda text: re.sub("<[^>]*>", "", text)        # noqa: E731
        r = self.go(danger=2, slovak=3)
        for text in (self.alert(r), message.tables(r["facts"]), message.brief(r["facts"]), message.story(r["facts"])):
            self.assertIn("Tatras PL 2", plain(text))
            self.assertIn("West Tatras SK 3", plain(text))
        self.assertIn("no bulletin: ", message.tables(r["facts"]))

    def test_regions_with_different_days(self):
        noon = datetime(TODAY.year, TODAY.month, TODAY.day, 20)
        level = lambda n, until: {"level": n, "problems": [], "until": until}      # noqa: E731
        found = message.areas({"danger": {"PL-12": level(2, noon + timedelta(days=1)), "PL-03": level(1, noon), "SK-01": level(1, noon), "SK-02": level(3, noon)}})
        self.assertEqual([(n, d["level"]) for n, d, _ in found], [("Tatras PL", 2), ("High Tatras SK", 3), ("Bieszczady", 1)])
        self.assertEqual(message.level_words(found, TODAY, plain=True), "Avalanche: Tatras PL 2 (tomorrow), High Tatras SK 3 (today), Bieszczady 1 (today)")

    def test_chart_comes_with_every_report_and_is_bought_once(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            r = self.go(folder=folder, compare=False)                       # /raport buys it, outside the log
            self.assertEqual(r["meteogram"], ("", b"png"))
            self.chart.assert_called_once()
            self.mb.assert_not_called()
            self.assertEqual(json.loads((folder / "extra.json").read_text()), {str(TODAY): bot.CHART_CREDITS})
            for compare in (False, True):                                   # the next ones use it again
                self.assertEqual(self.go(folder=folder, compare=compare)["meteogram"][1], b"png")
                self.chart.assert_not_called()
            midnight = datetime.combine(date.today(), datetime.min.time()).timestamp()
            os.utime(folder / "chart.png", (midnight, midnight))             # good for the whole day
            self.go(folder=folder)
            self.chart.assert_not_called()
            old = midnight - 60                                             # yesterday's is not
            os.utime(folder / "chart.png", (old, old))
            self.go(folder=folder, compare=False)
            self.chart.assert_called_once()
            (folder / "extra.json").write_text(json.dumps({str(TODAY): bot.CREDITS_PER_DAY}))
            os.utime(folder / "chart.png", (old, old))
            r = self.go(folder=folder)                                      # what /raport spent counts for the limit,
            self.chart.assert_not_called()
            self.assertTrue(r["meteogram"])                                 # so the older chart comes instead
            old -= bot.CHART_OLD_HOURS * 3600
            os.utime(folder / "chart.png", (old, old))
            r = self.go(folder=folder)
            self.assertIsNone(r["meteogram"])                               # and with none left, the report says so
            self.assertIn("No data: meteoblue", message.under_poster(r["facts"]))

    def test_snow_then_thaw_is_explained(self):
        r = self.go(mm=1.0, thaw=True)
        self.assertIsNone(r["alert"])
        for words in (message.brief, message.story, message.under_poster):
            self.assertIn("but thaw", words(r["facts"]))

    def test_the_day_after_tomorrow(self):
        facts = self.go(mm=0.4)["facts"]
        for words in (message.tables, message.brief, message.story):
            self.assertIn("Mon 12 Jan: ", words(facts))
        self.assertIsNone(message.soon(self.go(mm=0)["facts"]))

    def test_measured_and_forecast_parts(self):
        r = self.go(mm=0.4)
        k = message.kasprowy(r["facts"])
        self.assertEqual(k["fallen"], 10)
        self.assertAlmostEqual(k["fallen"] + k["coming"], k["days"][1]["fresh"])
        self.assertIn("10 fell, 7 to come", self.line(r))
        self.assertNotIn("fell", self.line(r, "West Tatras"))                           # the reading is from Kasprowy
        self.assertIn("Base + new since yesterday: Kasprowy 70 + 10", message.base_line(r["facts"]))

    def test_where_the_measured_part_comes_from(self):
        hours = [rules.at6(TODAY) - timedelta(hours=i) for i in range(24)]
        self.gauge = ({h: 0.5 for h in hours}, {h: -3.0 for h in hours})
        found = {r["spot"]["id"]: r for r in self.go()["facts"]["results"]}
        self.assertEqual(found["kasprowy"]["fallen"], 10)
        self.assertAlmostEqual(found["turbacz"]["fallen"], 12 * 0.73)
        self.assertIsNone(found["chopok"]["fallen"])                                     # borrowed from Kasprowy, so not measured
        self.assertAlmostEqual(found["chopok"]["days"][1]["fresh"], (10 + 9.6 * 0.73) / 2 + 9.6 * 0.73)
        self.assertIsNone(found["pilsko"]["fallen"])

    def test_quiet_day(self):
        r = self.go(mm=0, depth=(80.0, 80.0))
        self.assertIsNone(r["alert"])
        for words in (message.tables, message.brief, message.story, message.under_poster):
            self.assertIn("No powder", words(r["facts"]))

    def test_broken_sources_are_reported_and_give_no_go(self):
        r = self.go(broken=True)
        self.assertIsNone(r["alert"])
        self.assertIn("No data", message.tables(r["facts"]))
        for words in (message.brief, message.story, message.under_poster):      # it did snow, only the base is a mystery
            self.assertIn("thin or unknown base", words(r["facts"]))
            self.assertNotIn("No powder", words(r["facts"]))

    def test_each_chat_gets_the_alert_once_a_day(self):
        r = self.go()
        for alerted, expected in ((None, True), (str(TODAY - timedelta(days=1)), True), (str(TODAY), False)):
            out = bot.messages(r, {**chats.new(), "alerted": alerted}, TODAY)
            self.assertEqual(r["alert"][1] in [m.get("text") for m in out], expected)

    def test_credit_limits(self):
        self.go(log=[{"date": "2026-01-01", "credits": bot.CREDITS_TOTAL}])
        self.mb.assert_not_called()
        self.go(log=[{"date": str(TODAY), "credits": bot.CREDITS_PER_DAY}])
        self.mb.assert_not_called()


class Map(unittest.TestCase):
    def test_dark_chart(self):
        import io

        from PIL import Image

        from powder import draw
        chart = Image.new("RGB", (4, 1), "white")
        chart.putpixel((1, 0), (0, 0, 0))
        chart.putpixel((2, 0), (0, 80, 255))
        raw = io.BytesIO()
        chart.save(raw, "PNG")
        result = Image.open(io.BytesIO(bot.dark(raw.getvalue()))).convert("RGB")
        paper, ink, blue = (result.getpixel((x, 0)) for x in range(3))
        self.assertEqual(paper, draw.THEMES["dark"]["PAPER"])
        self.assertGreater(min(ink), 200)
        self.assertGreater(blue[2] - blue[0], 150)
        with mock.patch("sys.stderr"):
            self.assertEqual(bot.dark(b"not a picture"), b"not a picture")

    def test_renders_a_picture(self):
        from powder import draw
        from powder import map as snow_map
        spots = [{"name": "Kasprowy", "lat": 49.232, "lon": 19.982, "offset": [0, -1], "cm": 15, "weak": True},
                 {"name": "Pilsko", "lat": 49.545, "lon": 19.319, "offset": [1, 0], "cm": None}]
        for points in ([], [(49.2, 20.0, 25)]):
            picture = snow_map.render("near", "a", {"near": points, "bieszczady": []}, {"near": spots, "bieszczady": []})
            self.assertTrue(picture.startswith(b"\xff\xd8"))
        self.assertEqual([draw.snow_colour(c) for c, _ in draw.T.SNOW], [rgb for _, rgb in draw.T.SNOW])
        self.assertEqual(draw.snow_colour(500), draw.T.SNOW[-1][1])


class Links(unittest.TestCase):
    def test_every_spot_has_a_page_and_fits_on_its_map(self):
        from powder import map as snow_map
        for spot in json.loads((bot.ROOT / "spots.json").read_text())["spots"]:
            self.assertIn(f"/weather/week/{spot['page']}", message.link(spot))
            west, south, east, north = snow_map.PANELS[spot["map"]]["box"]
            self.assertTrue(west < spot["lon"] < east and south < spot["lat"] < north, spot["id"])

    def test_any_other_place_goes_by_coordinates(self):
        self.assertIn("/week/46.020N7.749E", message.link({"name": "A & B", "lat": 46.02, "lon": 7.749}))
        self.assertIn("A &amp; B</a>", message.link({"name": "A & B", "lat": -46.02, "lon": -7.749}))


if __name__ == "__main__":
    unittest.main()
