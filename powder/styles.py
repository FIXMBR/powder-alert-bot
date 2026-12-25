"""Four looks of the same report. Each chat has its own, chosen with "/wersja d" in Telegram."""
import re

from . import message
from .texts import say

STYLES = {"a": "full", "b": "short", "c": "story", "d": "card"}
WORDS = {"a": message.tables, "b": message.brief, "c": message.story}
CAPTION = 1024          # Telegram's limit for the text under a picture, without the tags


def choose(words, chat):
    """The answer to /wersja, which changes the look in this chat only."""
    letter = words[0].lower() if words else ""
    if letter not in STYLES:
        return say("style_help", now=chat["style"])
    chat["style"] = letter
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
