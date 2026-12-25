"""Four looks of the same report. The choice ("/wersja d" in Telegram) is kept in settings.json."""
import json
import re
from pathlib import Path

from . import message
from .texts import say

FILE = Path(__file__).resolve().parent.parent / "settings.json"
STYLES = {"a": "full", "b": "short", "c": "story", "d": "card"}
WORDS = {"a": message.tables, "b": message.brief, "c": message.story}
CAPTION = 1024          # Telegram's limit for the text under a picture, without the tags


def current():
    try:
        return json.loads(FILE.read_text()).get("style", "a")
    except (OSError, ValueError):
        return "a"


def choose(words):
    """The answer to /wersja."""
    letter = words[0].lower() if words else ""
    if letter not in STYLES:
        return say("style_help", now=current())
    FILE.write_text(json.dumps({"style": letter}) + "\n")
    return say("style_set", style=say("style_" + STYLES[letter]))


def report(letter, facts):
    """One message, for deliver(): a picture with the words under it. Without pictures only the words.

    The poster has no words under it; "instead" is what gets sent if the picture will not go through.
    """
    try:
        if letter == "d":
            from . import card
            return [{"photo": ("", card.render(facts)), "instead": message.under_poster(facts)}]
        from . import map as snow_map
        words, data = WORDS[letter](facts), facts["maps"]["near"]
        picture = snow_map.render("near", data["title"], data["points"], data["spots"])
        if len(re.sub("<[^>]*>", "", words)) <= CAPTION:
            return [{"photo": (words, picture)}]
        return [{"photo": ("", picture)}, {"text": words}]
    except (ImportError, OSError, KeyError, TypeError, ValueError, IndexError):
        return [{"text": WORDS.get(letter, message.tables)(facts)}]
