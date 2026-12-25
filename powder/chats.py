"""Everybody the bot writes to, a person or a group, each with an own look, own trips, and the daily report and alerts on or off.

Kept in chats.json: {chat id: {"name", "kind", "style", "theme", "daily", "alerts", "trips", ...}}. Nothing of one chat is shown in another.
"""
import json
import os
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "chats.json"


def new(name="", kind="private", daily=True):
    """alerts = powder alerts and storms far away. alerted = the last day this chat got the loud alert. gone = the bot was removed or blocked there."""
    return {"name": name, "kind": kind, "style": "d", "theme": "dark", "daily": daily, "alerts": True, "trips": [], "alerted": None, "gone": False}


def owner():
    return os.environ.get("TELEGRAM_CHAT_ID", "")


def load():
    """All chats, the owner first. Without a file: the owner and the group named in .env."""
    if FILE.exists():
        chats = {number: {**new(), **chat} for number, chat in json.loads(FILE.read_text()).items()}      # new settings get their default
    else:
        group = os.environ.get("TELEGRAM_GROUP_ID")
        chats = {group: new(kind="group")} if group else {}
    chats.setdefault(owner(), new())
    return dict(sorted(chats.items(), key=lambda c: c[0] != owner()))


def save(chats):
    temp = FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(chats, ensure_ascii=False, indent=2) + "\n")
    temp.chmod(0o600)           # names and trips of people
    temp.replace(FILE)


def groups(chats):
    return {i: c for i, c in chats.items() if c["kind"] == "group" and not c["gone"]}
