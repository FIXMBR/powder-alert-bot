import gzip
import json
import subprocess
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

from powder import __main__ as bot
from powder import chats, record, sources, texts

TODAY = date(2026, 12, 25)
ME, GROUP, FRIEND, STRANGER = "7", "-100", "8", "666"


class Telegram:
    """Stands in for Telegram: hands out the updates once and keeps what was sent."""

    def __init__(self, updates=(), members=(ME, FRIEND), broken=()):
        self.updates, self.members, self.broken = list(updates), members, broken
        self.sent, self.read = [], []

    def __call__(self, token, method, fields=None, photo=None):
        fields = fields or {}
        if method == "getUpdates":
            if "offset" in fields:
                self.read.append(fields["offset"])
                return {"result": []}
            return {"result": self.updates}
        if method == "getMe":
            return {"result": {"username": "Powder_bot"}}
        if method == "getChatMember":
            if fields["user_id"] not in self.members:
                raise sources.SourceError("Telegram: HTTP 400")
            return {"result": {"status": "member"}}
        if fields["chat_id"] in self.broken or photo in self.broken:
            raise sources.SourceError("Telegram: HTTP 403")
        self.sent.append((fields["chat_id"], fields.get("text") or fields["caption"]))
        return {"result": {}}

    def to(self, chat):
        return [t for c, t in self.sent if c == chat]


def says(text, sender=ME, chat=None):
    chat = chat or sender
    kind = {"type": "group", "title": "Ekipa"} if chat.startswith("-") else {"type": "private", "first_name": "Ola"}
    return {"message": {"chat": {"id": int(chat), **kind}, "from": {"id": int(sender)}, "text": text}}


def joins(status, sender=ME, chat=GROUP):
    return {"my_chat_member": {"chat": {"id": int(chat), "type": "supergroup", "title": "Ekipa <3"}, "from": {"id": int(sender)}, "new_chat_member": {"status": status}}}


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(texts.use, "en")
        for patch in (mock.patch.object(chats, "FILE", Path(folder.name) / "chats.json"), mock.patch("sys.stderr"), mock.patch.object(bot, "load_env"), mock.patch.object(bot, "show_trip"),
                      mock.patch.object(record, "DATA", Path(folder.name) / "data"),
                      mock.patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": ME, "TELEGRAM_GROUP_ID": GROUP, "POWDER_LANGUAGE": "en"})):
            patch.start()
            self.addCleanup(patch.stop)

    def inbox(self, *updates, **kw):
        telegram = Telegram([{"update_id": i, **u} for i, u in enumerate(updates, 1)], **kw)
        with mock.patch.object(sources, "telegram", telegram):
            bot.read_inbox(TODAY)
        return telegram

    def trips(self, chat):
        return [t["name"] for t in chats.load()[chat]["trips"]]


class Commands(Base):
    def test_every_chat_has_its_own_trips(self):
        t = self.inbox(says("/wyjazd chopok 06.01-10.01"), says("/wyjazd@powder_bot arlberg 06.01-10.01", FRIEND, GROUP),
                       says("/wyjazd pilsko 02.01-03.01", FRIEND), says("/wyjazdy"), says("/wyjazdy", FRIEND, GROUP), says("/usun chopok", FRIEND))
        self.assertEqual((self.trips(ME), self.trips(GROUP), self.trips(FRIEND)), (["Chopok"], ["Arlberg (AT)"], ["Pilsko"]))
        self.assertIn("Chopok", t.to(ME)[-1])
        self.assertNotIn("Chopok", " ".join(t.to(GROUP) + t.to(FRIEND)))
        self.assertNotIn("Arlberg", " ".join(t.to(ME) + t.to(FRIEND)))
        self.assertEqual(t.read, [2, 3, 4, 5, 6, 7])

    def test_help_explains_everything(self):
        for language in ("en", "pl"):
            with mock.patch.dict("os.environ", {"POWDER_LANGUAGE": language}), mock.patch.object(sources, "telegram") as telegram:
                bot.load_config()
                bot.set_menu()
                words = bot.help_text()
            menu = [c["command"] for c in json.loads(telegram.call_args_list[0].args[2]["commands"])]
            self.assertEqual([c for c in menu if c != "help" and f"/{c}" not in words], [])     # nothing in the menu is left out
            self.assertLess(len(words), 4000)                                                   # Telegram takes 4096
            self.assertNotRegex(words, r"[{}]")
            self.assertEqual(words.count("<b>"), words.count("</b>"))
        t = self.inbox(says("/help"), says("/pomoc", FRIEND, GROUP), says("/cokolwiek"), says("/cokolwiek", FRIEND, GROUP))
        self.assertIn("<b>", t.to(ME)[0])
        self.assertIn("/help", t.to(ME)[1])
        self.assertEqual(len(t.to(GROUP)), 1)

    def test_ratings(self):
        t = self.inbox(says("/ocena 8 kasprowy"), says("/ocena 10/10 mała fatra wczoraj puch po pas", FRIEND, GROUP), says("/ocena 3 Rohacze 28.12 beton"),
                       says("/ocena"), says("/ocena 11 chopok"), says("/ocena 5 chopok 31.02"))
        rows = [json.loads(x) for x in (record.DATA / record.RATINGS).read_text().splitlines()]
        self.assertEqual([(r["spot"], r["score"], r["day"], r["words"], r["from"]) for r in rows],
                         [("kasprowy", 8, "2026-12-25", "", "private"), ("mala-fatra", 10, "2026-12-24", "puch po pas", "group"), (None, 3, "2025-12-28", "beton", "private")])
        self.assertIn("8/10", t.to(ME)[0])
        self.assertTrue(all(x.startswith("/ocena") for x in t.to(ME)[2:]))
        self.assertFalse(any(number in str(rows) for number in (FRIEND + '"', GROUP, "Ola", "Ekipa")))

    def test_a_new_trip_is_shown_at_once(self):
        def shown():
            calls = [(c.args[0]["name"], c.args[2]) for c in bot.show_trip.call_args_list]
            bot.show_trip.reset_mock()
            return calls
        self.inbox(says("/wyjazd chopok 06.01-10.01"), says("/wyjazdy"), says("/alerty"))
        self.assertEqual(shown(), [("Chopok", ME)])
        self.inbox(says("/wyjazd chopok 06.01-10.01"))              # asking again shows it again
        self.assertEqual(shown(), [("Chopok", ME)])
        t = self.inbox(says("/urlop", FRIEND, GROUP), says("/urlop 02.01-08.01", FRIEND, GROUP), says("/urlop@powder_bot", FRIEND, GROUP), says("/urlop kiedys"))
        self.assertEqual(shown(), [("Holiday", GROUP)] * 2)
        self.assertEqual((self.trips(ME), self.trips(GROUP)), (["Chopok"], ["Holiday"]))
        self.assertEqual(t.to(GROUP)[0], "/urlop 06.02-10.02")
        self.assertIn("read these dates", t.to(ME)[0])

    def test_every_chat_has_its_own_look_and_daily_report(self):
        self.inbox(says("/wersja b"), says("/codziennie", FRIEND, GROUP))
        found = chats.load()
        self.assertEqual([(found[c]["style"], found[c]["daily"]) for c in (ME, GROUP)], [("b", True), ("d", False)])
        self.inbox(says("/codziennie", FRIEND, GROUP))
        self.assertTrue(chats.load()[GROUP]["daily"])
        for word, expected in (("off", False), ("wył", False), ("on", True), ("wł", True), ("nie", False)):
            self.inbox(says(f"/codziennie {word}"))
            self.assertEqual(chats.load()[ME]["daily"], expected, word)

    def test_settings_show_this_chat_only(self):
        t = self.inbox(says("/wyjazd chopok 06.01-10.01"), says("/alerty"), says("/ustawienia"), says("/ustawienia", FRIEND, GROUP))
        self.assertEqual(t.to(ME)[1], t.to(ME)[2])              # a switch answers with the same overview
        self.assertEqual(t.to(ME)[2].split("\n")[:4], ["Daily report: on", "Alerts: off", "Look: d, poster", "Theme: dark"])
        self.assertEqual(t.to(GROUP)[0].split("\n")[:4], ["Daily report: on", "Alerts: on", "Look: d, poster", "Theme: dark"])
        self.assertIn("Trips: Chopok, Wed 6 Jan – Sun 10 Jan", t.to(ME)[2])
        self.assertIn("Trips: none", t.to(GROUP)[0])

    def test_theme(self):
        for words, expected in (("", "light"), ("", "dark"), (" jasny", "light"), (" light", "light"), (" ciemny", "dark")):
            self.inbox(says(f"/motyw{words}"))
            self.assertEqual((chats.load()[ME]["theme"], chats.load()[GROUP]["theme"]), (expected, "dark"), words)

    def test_chats_saved_before_a_setting_existed(self):
        old = chats.new()
        del old["alerts"]
        chats.save({ME: old})
        self.assertTrue(chats.load()[ME]["alerts"])

    def test_strangers_are_turned_away(self):
        t = self.inbox(says("/wyjazd chopok 06.01-10.01", STRANGER), says("/raport", STRANGER), says("/start", STRANGER, "-200"), says("hej", STRANGER))
        self.assertEqual(set(chats.load()), {ME, GROUP})
        self.assertEqual({c for c, _ in t.sent}, {STRANGER})
        self.assertTrue(all("members of our group" in x for x in t.to(STRANGER)))
        self.assertEqual(len(t.to(STRANGER)), 2)

    def test_somebody_who_wrote_in_the_group_is_let_in_when_telegram_will_not_say(self):
        t = self.inbox(says("/start", FRIEND, GROUP), says("/start", FRIEND), members=())
        self.assertIn("/ustawienia", t.to(FRIEND)[0])
        self.assertFalse(chats.load()[FRIEND]["daily"])         # the group has it already

    def test_talk_and_other_bots_are_ignored(self):
        t = self.inbox(says("ale puch", FRIEND, GROUP), says("/raport@other_bot", FRIEND, GROUP), says("/ankieta", FRIEND, GROUP))
        self.assertEqual(t.sent, [])

    def test_one_unreachable_chat_does_not_stop_the_others(self):
        t = self.inbox(says("/wyjazdy", FRIEND, GROUP), says("/wyjazdy"), broken=(GROUP,))
        self.assertEqual(len(t.to(ME)), 1)

    def test_groups_come_and_go(self):
        t = self.inbox(joins("member", chat="-300"), joins("member", STRANGER, "-400"), joins("kicked"))
        found = chats.load()
        self.assertEqual((set(found), found[GROUP]["gone"], found["-300"]["daily"]), ({ME, GROUP, "-300"}, True, True))
        self.assertEqual({c for c, _ in t.sent}, {ME})
        self.assertIn("Ekipa &lt;3", t.sent[0][1])
        self.inbox(says("/start", chat="-400"), joins("administrator"))     # the owner's word is enough
        found = chats.load()
        self.assertFalse(found["-400"]["gone"] or found[GROUP]["gone"])

    def test_group_with_a_new_number_keeps_its_trips(self):
        self.inbox(says("/wyjazd chopok 06.01-10.01", chat=GROUP), {"message": {"chat": {"id": int(GROUP), "type": "group"}, "migrate_to_chat_id": -1009}})
        self.assertEqual(self.trips("-1009"), ["Chopok"])
        self.assertNotIn(GROUP, chats.load())

    def test_menu_is_the_same_everywhere(self):
        with mock.patch.object(sources, "telegram") as telegram:
            bot.set_menu()
        sets = [c.args[2] for c in telegram.call_args_list if c.args[1] == "setMyCommands"]
        self.assertEqual({json.loads(f["scope"])["type"] for f in sets}, {"all_private_chats", "all_group_chats"})
        self.assertIn("codziennie", sets[0]["commands"])


class Reports(Base):
    result = {"facts": {"maps": None, "danger": {}}, "alert": ("🚨", "ALERT"), "storms": ["STORM"], "meteogram": ("CHART", b"x"),
              "entry": {"date": "2026-12-25"}, "log": []}

    def setUp(self):
        super().setUp()
        for patch in (mock.patch.object(bot.styles, "report", lambda style, facts: [{"photo": (f"DIGEST {style}", b"x")}]),
                      mock.patch.object(bot, "trip_reports", lambda trips, *a: [{"text": f"TRIP {t['name']}"} for t in trips]), mock.patch.object(bot, "write_log")):
            patch.start()
            self.addCleanup(patch.stop)
        self.set(ME, trips=[{"name": "MINE"}])

    def set(self, chat, **values):
        found = chats.load()
        found.setdefault(chat, chats.new())
        found[chat].update(values)
        chats.save(found)

    def main(self, **kw):
        telegram = Telegram(**kw)
        with mock.patch.object(sources, "telegram", telegram), mock.patch.object(bot, "run", return_value=dict(self.result)) as self.run_, \
                mock.patch("sys.argv", ["powder"]):
            self.assertEqual(bot.main(), 0)
        return telegram

    def test_every_run_is_recorded(self):
        noon = datetime(2026, 12, 25, 12)
        self.result = {**self.result, "raw": {"date": TODAY, "sources": {"imgw_hourly": ({noon: 1.234, noon + timedelta(hours=2): 3}, {})}, "places": {"kasprowy": {"days": {1: {"fresh": None}}}}}}
        self.main()
        files = list((record.DATA / "raw").glob("*.json.gz"))
        self.assertEqual(len(files), 1)
        kept = json.loads(gzip.decompress(files[0].read_bytes()))
        self.assertEqual(kept["sources"]["imgw_hourly"][0], {"from": "2026-12-25T12", "hourly": [1.23, None, 3]})
        self.assertNotIn("MINE", str(kept))
        files[0].rename(files[0].with_name("2026-12-25T0837.json.gz"))
        self.ask()                                                      # so soon after, /raport adds nothing
        self.assertEqual(len(list((record.DATA / "raw").glob("*.json.gz"))), 1)

    def test_backup(self):
        remote = record.DATA.parent / "remote.git"
        record.DATA.mkdir()
        for words in (["init", "-q", "--bare", str(remote)], ["init", "-q", str(record.DATA)], ["-C", str(record.DATA), "remote", "add", "origin", str(remote)],
                      ["-C", str(record.DATA), "config", "user.name", "x"], ["-C", str(record.DATA), "config", "user.email", "x@x"]):
            subprocess.run(["git", *words], check=True, capture_output=True)
        (record.DATA / "before-chats").mkdir()
        for name in ("log.jsonl", "secret.json", "before-chats/trips.json"):
            (record.DATA / name).write_text("x")
        self.main()
        sent = subprocess.run(["git", "-C", str(remote), "ls-tree", "-r", "--name-only", "main"], capture_output=True, text=True).stdout.split()
        self.assertEqual([n for n in sent if not n.startswith("raw/")], [".gitignore", "log.jsonl"])
        subprocess.run(["git", "-C", str(record.DATA), "remote", "set-url", "origin", str(remote) + "-gone"], check=True)
        t = self.main()
        self.assertIn("Backup of the records failed", t.to(ME)[-1])
        self.assertNotIn("Backup", " ".join(t.to(GROUP)))

    def test_group_gets_everything_but_my_trips(self):
        self.set(GROUP, style="b", trips=[{"name": "OURS"}])
        t = self.main()
        self.assertEqual(t.to(ME), ["🚨", "ALERT", "STORM", "DIGEST d", "CHART", "TRIP MINE"])
        self.assertEqual(t.to(GROUP), ["🚨", "ALERT", "STORM", "DIGEST b", "CHART", "TRIP OURS"])

    def test_without_the_daily_report_alerts_and_trips_still_come(self):
        self.set(ME, daily=False)
        self.assertEqual(self.main().to(ME), ["🚨", "ALERT", "STORM", "TRIP MINE"])
        self.assertTrue(self.run_.call_args.kwargs["with_chart"])
        self.set(GROUP, daily=False)
        self.main()
        self.assertFalse(self.run_.call_args.kwargs["with_chart"])      # nobody would see it, so it is not bought

    def test_without_alerts_the_report_and_trips_still_come(self):
        self.set(ME, alerts=False)
        self.assertEqual(self.main().to(ME), ["DIGEST d", "CHART", "TRIP MINE"])
        self.assertIsNone(chats.load()[ME]["alerted"])
        self.set(ME, daily=False)
        t = self.main()
        self.assertEqual(t.to(ME), ["TRIP MINE"])
        self.set(GROUP, alerted=None)
        self.assertIn("ALERT", self.main().to(GROUP))
        self.assertEqual(self.ask().to(ME)[1:], ["DIGEST d", "CHART", "TRIP MINE"])

    def test_alert_comes_once_a_day_to_each_chat(self):
        self.main()
        t = self.main()
        self.assertNotIn("ALERT", t.to(ME) + t.to(GROUP))
        self.set(GROUP, alerted=None)
        t = self.main()
        self.assertIn("ALERT", t.to(GROUP))
        self.assertNotIn("ALERT", t.to(ME))

    def test_trouble_in_one_chat_reaches_only_me(self):
        self.set(FRIEND, daily=True)
        t = self.main(broken=(GROUP,))
        self.assertIn("403", t.to(ME)[-1])
        self.assertIn("DIGEST d", t.to(FRIEND))

    def test_a_chat_that_is_gone_gets_nothing(self):
        self.set(GROUP, gone=True)
        self.assertEqual(self.main().to(GROUP), [])

    def ask(self, *who, **run):
        with mock.patch.object(bot, "run", **(run or {"return_value": dict(self.result)})) as self.run_:
            return self.inbox(says("/raport@powder_bot", *who))

    def test_report_on_demand_goes_to_the_chat_that_asked(self):
        self.set(ME, daily=False)                                       # asking still brings the whole report
        t = self.ask()
        self.assertEqual({c for c, _ in t.sent}, {ME})
        self.assertEqual(t.to(ME)[-3:], ["DIGEST d", "CHART", "TRIP MINE"])
        self.assertFalse(self.run_.call_args.kwargs["compare"])         # nothing for the log
        bot.write_log.assert_not_called()
        self.assertFalse(chats.load()[ME]["daily"])
        t = self.ask(FRIEND, GROUP)
        self.assertEqual({c for c, _ in t.sent}, {GROUP})
        self.assertNotIn("TRIP MINE", t.to(GROUP))
        t = self.ask(FRIEND, GROUP, side_effect=sources.SourceError("Open-Meteo: HTTP 500"))
        self.assertIn("HTTP 500", t.to(GROUP)[-1])

    def test_report_survives_a_failed_picture(self):
        telegram = Telegram(broken=(b"x",))
        with mock.patch.object(sources, "telegram", telegram):
            bot.deliver({"photo": ("", b"x"), "instead": "DIGEST"}, ME)
            bot.deliver({"photo": ("CHART", b"x"), "quiet": True}, ME)
        self.assertEqual(telegram.sent, [(ME, "DIGEST")])


if __name__ == "__main__":
    unittest.main()
