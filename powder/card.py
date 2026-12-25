"""D: the report as one poster for a phone. Needs Pillow and numpy."""
import re
from datetime import timedelta
from html import unescape

from . import map as snow_map
from . import message, rules
from .draw import LEVELS, T, Canvas, ink_on, sky, snow_colour
from .texts import day_name, day_range, local, say, weekday

W, PAD = 1080, 44
ASPECTS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")


def headline(c, facts):
    """Date, the number of the day and where it falls. Returns where the next block starts."""
    c.text(PAD, 62, day_name(facts["today"] + timedelta(days=1)).upper(), 30, T.SOFT, "Bold")
    wait = [r for r in message.chosen(facts, "wait") if r["days"][1]["fresh"] >= rules.LOOK_CM]
    good = message.chosen(facts, "jackpot", "epic", "loud", "look")
    thin = message.chosen(facts, "thin")
    poor = thin or message.chosen(facts, "thaw")
    if wait:
        width = c.text(PAD - 4, 182, say("wait"), 104, T.WARN, "ExtraBold")
        x, places, note = PAD + width + 32, wait, f"{message.cm(wait[0]['days'][1]['fresh'])} cm. {message.level_words(message.areas(facts, message.codes_of(wait[0]['spot'])), facts['today'], plain=True)}"
    elif good or poor:
        places = good or poor
        best = places[0]["days"][1]
        width = c.text(PAD - 4, 182, message.cm(best["fresh"]), 124, snow_colour(max(best["fresh"], 14)), "ExtraBold")
        width += c.text(PAD + width + 8, 182, "cm", 52, snow_colour(max(best["fresh"], 14)), "Bold") + 8
        places = [r for r in places if r["days"][1]["fresh"] >= best["fresh"] - 3]
        parts = message.fallen(places[0])
        if parts and not all(message.fallen(r) for r in places[:3]):
            parts = f"{local(places[0]['spot'])}: {parts}"          # the other places have no station of their own
        x, note = PAD + width + 32, ", ".join(w for w in (parts, say(best["wind_label"]), message.sky_words(best)) if w) if good else say("weak" if thin else "wet")
    else:
        c.text(PAD - 3, 170, say("nothing"), 84, T.INK, "ExtraBold")
        return 218
    names = ", ".join(local(r["spot"]) for r in places[:3])
    c.text(x, 132, names, 42, T.INK, "Bold", fit=W - PAD - x)
    c.text(x, 178, note, 28, T.SOFT if good and not wait else T.AMBER, fit=W - PAD - x)
    return 218


def days(c, facts, y):
    """Three days on Kasprowy."""
    home, column = message.kasprowy(facts), (W - 2 * PAD + 20) / 3
    for n in (1, 2, 3):
        d, x = home["days"][n], PAD + (n - 1) * column
        w = d["weather"]
        c.box(x, y, column - 20, 146, T.PANEL, 18)
        c.text(x + 22, y + 42, day_name(facts["today"] + timedelta(days=n)), 26, T.INK, "Bold")
        if w:
            sky(c, x + column - 84, y + 52, w["sky"], 32)
            c.text(x + 22, y + 86, message.span(w["low"], w["high"]), 34, T.INK, "Bold")
        strong = d["wind"] is not None and d["wind"] > 30
        tint = T.AMBER if strong else T.SOFT
        left = x + 22
        if d["direction"] is not None:
            c.arrow(left + 9, y + 115, 11, d["direction"], tint)
            left += 30
        c.text(left, y + 123, f"{message.cm(d['wind'])} km/h", 24, tint, "Semibold")
        if w:
            c.text(x + column - 84, y + 123, say(w["sky"]), 21, T.SOFT, anchor="ms", fit=112)
    return y + 146


def avalanche(c, facts, x, y, width):
    """The level of every region, and for the Polish Tatras the problems and the slopes. Returns the height."""
    found, today, height = message.areas(facts), facts["today"], 304
    c.box(x, y, width, height, T.PANEL, 18)
    days = [message.danger_day(d, today) for _, d, _ in found]
    usual = max(days, key=days.count) if days else ""
    c.text(x + 24, y + 42, f"{say('avalanche')} {usual}".strip().upper(), 21, T.DIM, "Bold")
    if not found:
        c.text(x + 24, y + 130, "?", 72, T.SOFT, "ExtraBold")
        return height
    main = facts["danger"].get("PL-12")
    left = x + 24
    if main and main["level"] in LEVELS:
        tint = LEVELS[main["level"]]
        c.box(left, y + 64, 84, 84, tint, 16)
        c.text(left + 42, y + 106, str(main["level"]), 60, ink_on(tint), "ExtraBold", "mm")
        c.text(left + 100, y + 98, say("area_pl"), 28, T.INK, "Bold", fit=150)
        own_day = message.danger_day(main, today)
        c.text(left + 100, y + 134, own_day if own_day != usual else say(f"level_{main['level']}"), 23, T.SOFT, fit=150)
        for i, p in enumerate(sorted(main["problems"], key=lambda p: p == "new snow")[:3]):
            c.text(left, y + 190 + i * 32, say(p), 23, T.SOFT, fit=235)
        slopes = {side: {a for p in main.get("details", []) for a in p["aspects"] if (p["type"] == "new snow") == side} for side in (False, True)}
        soft = tuple((a + b) // 2 for a, b in zip(tint, T.PANEL))
        if slopes[False] or slopes[True]:       # the slopes the bulletin names, by direction; paler = named only for new snow
            cx, cy, r = x + 385, y + 168, 80
            for i, aspect in enumerate(ASPECTS):
                c.slice(cx, cy, r, -112.5 + 45 * i, -67.5 + 45 * i, tint if aspect in slopes[False] else soft if aspect in slopes[True] else T.LINE, T.PANEL)
            for aspect, dx, dy in (("N", 0, -1), ("E", 1, 0), ("S", 0, 1), ("W", -1, 0)):
                c.text(cx + dx * (r + 20), cy + dy * (r + 20), aspect, 21, T.SOFT, "Bold", "mm")
    others = [f for f in found if f[0] != say("area_pl")]
    top, step, right = y + 26, min(38, (height - 40) / max(len(others), 1)), x + 540
    for i, (name, d, _) in enumerate(others):
        row, tint = top + i * step, LEVELS.get(d["level"], T.LINE)
        c.box(right, row, 32, 30, tint, 8)
        c.text(right + 16, row + 15, str(d["level"]), 22, ink_on(tint), "ExtraBold", "mm")
        c.text(right + 46, row + 24, name, 24, T.INK, "Semibold", fit=300)
        if message.danger_day(d, today) != usual:
            c.text(x + width - 24, row + 24, message.danger_day(d, today), 21, T.SOFT, anchor="rs")
    return height


def ground(c, facts, x, y, width, height):
    """Old snow and new snow apart, only from stations that measure it. On the right the last week on Kasprowy."""
    c.box(x, y, width, height, T.PANEL, 18)
    old_tint, new_tint = T.OLD, snow_colour(14)
    c.box(x + 24, y + 25, 18, 18, old_tint, 4)
    used = 26 + c.text(x + 50, y + 42, say("base").upper(), 21, T.DIM, "Bold")
    c.box(x + 48 + used, y + 25, 18, 18, new_tint, 4)
    c.text(x + 74 + used, y + 42, say("new").upper(), 21, T.DIM, "Bold")
    rows = message.on_the_ground(facts)
    if not rows:
        c.text(x + 24, y + 120, "?", 72, T.SOFT, "ExtraBold")
    for i, (name, old, new, when) in enumerate(rows):
        line = y + 92 + i * 42
        c.text(x + 24, line, name + (f" ({weekday(when)})" if when else ""), 24, T.INK, "Semibold", fit=212)
        c.text(x + 300, line, f"{old:.0f}", 30, T.INK, "Bold", "rs")
        if new:
            c.text(x + 312, line, f"+ {new:.0f}", 30, new_tint, "Bold")
        c.text(x + 412, line, "cm", 21, T.SOFT, anchor="rs")
    today, depth, coming = facts["today"], facts["depth"], message.kasprowy(facts)["coming"] or 0
    span = [today + timedelta(days=i) for i in range(-6, 2)]
    known = [d for d in span if d in depth]
    if not known:
        return
    left, bottom, tall, last = x + 450, y + height - 40, height - 88, depth[max(known)]
    c.text(x + width - 24, y + 42, "KASPROWY", 21, T.DIM, "Bold", "rs")
    step = (width - 450 - 15) / len(span)
    high = max([depth[d] for d in known] + [last + coming])
    for i, d in enumerate(span):
        bx = left + i * step
        if d in depth or d > max(known):
            total = depth.get(d, last)
            new = max(total - depth.get(d - timedelta(days=1), total), 0) if d in depth else 0
            c.box(bx, bottom - total / high * tall, step - 9, total / high * tall, old_tint if d in depth else T.LINE, 4)
            if new >= 1:
                c.box(bx, bottom - total / high * tall, step - 9, max(new / high * tall, 4), new_tint, 4)
            if d > today and coming >= 1:       # still a forecast, so paler
                extra = max(coming / high * tall, 4)
                c.box(bx, bottom - total / high * tall - extra, step - 9, extra, tuple((a + b) // 2 for a, b in zip(new_tint, T.PANEL)), 4)
        c.text(bx + (step - 9) / 2, bottom + 26, weekday(d), 17, T.INK if d == today else T.DIM, "Bold" if d == today else "Regular", "ms")


def render(facts):
    c = Canvas(W, 2200)
    y = headline(c, facts)
    near = facts["maps"]["near"]
    c.paste(snow_map.picture("near", near["points"], near["spots"]).image, 0, y)
    y = days(c, facts, y + snow_map.size_of(snow_map.PANELS["near"])[1] + 20) + 20
    y += avalanche(c, facts, PAD, y, W - 2 * PAD) + 20
    ground(c, facts, PAD, y, W - 2 * PAD, 214)
    y += 214
    for note in [*message.warnings(facts), message.broken(facts)]:
        if note:
            c.disc(PAD + 9, y + 40, 6, T.AMBER)
            c.text(PAD + 28, y + 49, unescape(re.sub("<[^>]*>", "", note)), 25, T.AMBER, "Semibold", fit=W - 2 * PAD - 28)
            y += 40
    good = message.chosen(facts, "heads-up", ahead=2)[:3]
    if good:
        words = f"{day_name(facts['today'] + timedelta(days=2))}: " + ", ".join(f"{local(r['spot'])} {message.cm(r['days'][2]['fresh'])} cm" for r in good)
        c.disc(PAD + 9, y + 40, 6, snow_colour(14))
        c.text(PAD + 28, y + 49, words[:1].upper() + words[1:], 25, snow_colour(14), "Semibold", fit=W - 2 * PAD - 28)
        y += 40
    found = sorted(((s, h) for s, h in facts["far"] if h and h["chance"] >= rules.HORIZON_CHANCE), key=lambda q: -q[1]["chance"])[:3]
    if found:
        y += 56
        c.text(PAD, y, say("later").upper(), 21, T.DIM, "Bold")
        y += 16
    for s, h in found:
        goal = rules.TRIP_CM if s["group"] == "trip" else rules.LOUD_CM
        c.text(PAD, y + 28, message.short(local(s)), 25, T.INK, "Semibold", fit=220)
        c.box(PAD + 236, y + 12, 330, 16, T.PANEL, 8)
        c.box(PAD + 236, y + 12, max(330 * h["chance"], 16), 16, snow_colour(goal), 8)
        c.text(PAD + 586, y + 28, say("chance", chance=round(h["chance"] * 100), cm=goal), 25, T.INK, "Semibold")
        c.text(W - PAD, y + 28, day_range(h["first"], h["last"]), 25, T.SOFT, anchor="rs")
        y += 42
    c.text(PAD, y + 40, say("map_credit"), 14, T.DIM)
    return c.jpeg(1440, y + 62)
