"""Keeps everything the bot saw and decided, to make it better after the winter: data/raw (one file for each run), data/ratings.jsonl.

data/ is a git repository of its own, for a private remote. Nothing about chats, people or their trips goes in here.
"""
import gzip
import json
import re
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from . import trips
from .texts import day_name, local, say

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW, RATINGS = "raw", "ratings.jsonl"           # inside DATA
AGAIN_HOURS = 3                                 # /raport adds a record only if the last one is older than this
KEEP = "*\n!.gitignore\n!log.jsonl\n!ratings.jsonl\n!raw/\n!raw/*.json.gz\n"


def plain(value):
    """As JSON can hold it. An hourly series {time: value} becomes {"from": first hour, "hourly": [...]}, with null for gaps."""
    if isinstance(value, dict):
        if value and all(isinstance(k, datetime) for k in value):
            first, last = min(value), max(value)
            return {"from": first.isoformat(timespec="hours"),
                    "hourly": [plain(value.get(first + timedelta(hours=i))) for i in range(round((last - first).total_seconds() / 3600) + 1)]}
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [plain(v) for v in value]
    if isinstance(value, float):
        return round(value, 2)
    return value if value is None or isinstance(value, (str, int, bool)) else str(value)


def _git(*words, where=None):
    done = subprocess.run(["git", "-C", str(where or DATA), *words], capture_output=True, text=True, timeout=60)
    if done.returncode:
        raise OSError(f"git {words[0]}: {(done.stderr.strip().splitlines() or ['failed'])[-1]}")
    return done.stdout.strip()


def save(raw, only_if_old=False):
    """One run of the bot. A problem here must never cost anybody the report, so it is only written to the journal."""
    try:
        folder = DATA / RAW
        folder.mkdir(parents=True, exist_ok=True)
        if only_if_old and any(time.time() - p.stat().st_mtime < AGAIN_HOURS * 3600 for p in folder.glob("*.json.gz")):
            return
        try:
            version = _git("rev-parse", "--short", "HEAD", where=ROOT)      # which rules made these decisions
        except (OSError, subprocess.SubprocessError):
            version = None
        made = datetime.now()
        body = json.dumps({"made": made.isoformat(timespec="seconds"), "version": version, **plain(raw)}, ensure_ascii=False, separators=(",", ":"))
        (folder / f"{made:%Y-%m-%dT%H%M}.json.gz").write_bytes(gzip.compress(body.encode(), 9))
    except (OSError, TypeError, ValueError) as err:
        print(f"record: {err}", file=sys.stderr)


def rate(words, spots, today, kind):
    """/ocena 8 kasprowy [wczoraj | 26.12] [a few words]: how a day out really was."""
    score = re.fullmatch(r"(10|[1-9])(?:/10)?", words[0]) if words else None
    if not score or len(words) < 2:
        return say("rate_help")
    rest, place = words[1:], None
    for count in range(min(3, len(rest)), 0, -1):           # "mala fatra" before "mala"
        place = trips.known_place(" ".join(rest[:count]), spots)
        if place:
            rest = rest[count:]
            break
    if not place:                                           # somewhere we do not know: still worth keeping
        place, rest = {"id": None, "name": rest[0]}, rest[1:]
    day = today
    if rest and trips.plain(rest[0]) in ("wczoraj", "yesterday"):
        day, rest = today - timedelta(days=1), rest[1:]
    elif rest and (found := re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.?", rest[0])):
        try:
            day = date(today.year, int(found[2]), int(found[1]))
            day = day if day <= today else day.replace(year=today.year - 1)
        except ValueError:
            return say("rate_help")
        rest = rest[1:]
    DATA.mkdir(exist_ok=True)
    with (DATA / RATINGS).open("a") as file:
        file.write(json.dumps({"day": str(day), "score": int(score[1]), "spot": place["id"], "place": place["name"], "words": " ".join(rest),
                               "from": kind, "written": str(today)}, ensure_ascii=False) + "\n")
    return say("rate_saved", place=local(place), day=day_name(day), score=score[1])


def backup():
    """Commits the new records and sends them to the private remote, once there is one. Raises OSError when that fails."""
    if not (DATA / ".git").exists():
        return
    (DATA / ".gitignore").write_text(KEEP)
    try:
        _git("add", "-A")
        if _git("status", "--porcelain"):
            _git("commit", "-qm", f"Records up to {date.today()}")
        if _git("remote"):
            _git("push", "-q", "origin", "HEAD:main")
    except subprocess.SubprocessError as err:
        raise OSError(f"git: {type(err).__name__}") from None
