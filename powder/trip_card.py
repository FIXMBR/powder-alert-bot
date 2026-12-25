"""Pictures for /wyjazd (one place, day by day) and /urlop (all places, side by side). Needs Pillow and numpy."""
from datetime import date

from . import message, rules, trips, vacation
from .draw import LEVELS, SUN, T, Canvas, ink_on, mix, sky, snow_colour
from .texts import day_name, local, say, weekday

W, PAD = 1080, 44
WINDY = 45              # km/h: from here the wind is drawn as a warning


def number(value):
    """One decimal, with a comma in Polish."""
    return f"{value:.1f}".replace(".", say("comma"))


def when(trip, today):
    """'śr 6 sty – ndz 10 sty · za 12 dni'"""
    start, end = date.fromisoformat(trip["from"]), date.fromisoformat(trip["to"])
    away = (start - today).days
    return f"{day_name(start)} – {day_name(end)}  ·  {message.starts(away)}"


def columns(count, left, right):
    step = (right - left) / count
    return step, [left + i * step for i in range(count)]


def curve(c, hours, place, top, height, low, high, tint, back):
    """The middle of the scenarios as a line inside the band that holds 60 % of them. hours = [(x, low, middle, high)]."""
    def y(value):
        return top + height - (value - low) / (high - low) * height
    if len(hours) < 2:
        return y
    c.area([(place(t), y(b)) for t, _, _, b in hours] + [(place(t), y(a)) for t, a, _, _ in reversed(hours)], mix(tint, back, .2))
    c.line([(place(t), y(m)) for t, _, m, _ in hours], tint, 3.5)
    return y


def scale(values, step, least):
    """Round limits around the values, at least `least` apart."""
    low, high = (min(values) // step) * step, -(-max(values) // step) * step
    return (low, high) if high - low >= least else (low, low + least)


def came_true(c, x, y, step, height, share, back, size):
    """How often forecasts this far ahead were right. Empty where nobody knows."""
    if share is None:
        c.text(x + step / 2, y + height / 2, "?", size, T.DIM, "Bold", "mm")
        return
    fill = mix(T.INK, back, .02 + .3 * share)
    c.box(x + 5, y, step - 10, height, fill, 7)
    c.text(x + step / 2, y + height * .7, f"{round(share * 100)}%", size, ink_on(fill), "Bold", "ms")


def trip(where, found, danger, today):
    """found = trips.outlook(..., before=3)"""
    days, c = found["days"], Canvas(W, 1500)
    away = (date.fromisoformat(where["from"]) - today).days
    c.text(PAD, 62, when(where, today).upper(), 28, T.SOFT, "Bold")
    level = danger and away <= 3 and danger["level"]
    c.text(PAD - 3, 142, message.short(local(where)), 76, T.INK, "ExtraBold", fit=W - 2 * PAD - (250 if level else 0))
    if level in LEVELS:
        c.box(W - PAD - 84, 60, 84, 84, LEVELS[level], 16)
        c.text(W - PAD - 42, 102, str(level), 60, ink_on(LEVELS[level]), "ExtraBold", "mm")
        c.text(W - PAD - 100, 96, say("avalanche"), 24, T.INK, "Bold", "rs")
        c.text(W - PAD - 100, 128, message.danger_day(danger, today), 22, T.SOFT, anchor="rs")
    own = [d for d in days if d["trip"]]
    facts = [say("trip_powder", chance=round(found["chance"] * 100))] if found["chance"] is not None else []
    best = max((d for d in own if d["best"] is not None), key=lambda d: d["best"], default=None)
    if best and best["best"] >= .1:
        facts.append(say("trip_best", day=day_name(best["day"]), chance=round(best["best"] * 100)))
    c.text(PAD, 192, "  ·  ".join(facts), 28, T.INK, "Semibold", fit=W - 2 * PAD)
    y = 214
    if (own[0]["day"] - today).days > 7:
        c.text(PAD, 230, message.first_up(say("trip_trend")), 25, T.AMBER, "Semibold")
        y = 252

    left, right = PAD + 118, W - PAD
    step, xs = columns(len(days), left, right)
    first = trips.midnight(days[0]["day"])

    def place(t):
        return left + (t - first).total_seconds() / 86400 * step

    known = [rules.came_true((d["day"] - today).days) for d in days]
    bottom = y + (884 if any(known) else 838)
    for d, x in zip(days, xs):
        if d["trip"]:
            c.box(x + 2, y, step - 4, bottom - y, T.PANEL, 10)
    tag = min(26, step * .36)
    for d, x in zip(days, xs):
        c.text(x + step / 2, y + 36, weekday(d["day"]), tag, T.INK if d["trip"] else T.DIM, "Bold" if d["trip"] else "Regular", "ms")
        c.text(x + step / 2, y + 66, str(d["day"].day), tag, T.INK if d["trip"] else T.DIM, "Bold" if d["trip"] else "Regular", "ms")
        sky(c, x + step / 2, y + 108, d["sky"], min(26, step * .32))

    def label(words, unit, at):
        c.text(PAD, at + 20, words, 22, T.SOFT, "Bold", fit=112)
        c.text(PAD, at + 46, unit, 20, T.DIM)

    def rule(at, words, tint=None):
        c.line([(left, at), (right, at)], tint or T.LINE, 1)
        c.text(left - 8, at + 7, words, 19, T.DIM, anchor="rs")

    top, tall = y + 164, 170
    temps = [v for _, *three in found["temp"] for v in three]
    low, high = scale(temps, 5, 10)
    label(say("temperature"), "°C", top)
    for mark in range(int(low), int(high) + 1, 5 if high - low <= 20 else 10):
        rule(top + tall - (mark - low) / (high - low) * tall, message.degrees(mark), T.AMBER if mark == 0 else None)
    curve(c, found["temp"], place, top, tall, low, high, T.INK, T.PANEL)

    top, tall = y + 390, 150
    label(say("snow"), "cm", top)
    most = max(10, max(d["new"][2] for d in days))
    c.line([(left, top + tall), (right, top + tall)], T.LINE, 1)
    for d, x in zip(days, xs):
        few, middle, much = d["new"]
        wide = min(step * .62, 54)
        for value, share in ((much, .38), (middle, 1)):         # pale = possible, solid = the middle scenario
            if value >= .5:
                size = max(value / most * (tall - 26), 4)
                c.box(x + (step - wide) / 2, top + tall - size, wide, size, mix(snow_colour(max(much, 8)), T.PANEL if d["trip"] else T.PAPER, share), 4)
        if much >= .5:
            few, much = message.cm(few), message.cm(much)
            c.text(x + step / 2, top + tall - max(d["new"][2] / most * (tall - 26), 4) - 8, few if few == much else f"{few}–{much}", min(22, step * .3), T.INK, "Bold", "ms")

    top, tall = y + 590, 130
    gusts = [v for _, *three in found["wind"] for v in three]
    high = max(60, scale(gusts, 20, 20)[1])
    label(say("wind"), "km/h", top)
    for mark in range(0, int(high) + 1, 20 if high <= 80 else 40):
        rule(top + tall - mark / high * tall, str(mark))
    curve(c, found["wind"], place, top, tall, 0, high, T.SOFT, T.PANEL)
    limit = top + tall - WINDY / high * tall
    c.line([(left, limit), (right, limit)], T.AMBER, 1.5)

    for at, words, key, tint in ((y + 742, say("powder_row"), "powder", snow_colour(14)), (y + 788, message.first_up(say("sun")), "clear", SUN)):
        c.text(PAD, at + 28, words, 22, T.SOFT, "Bold", fit=112)
        for d, x in zip(days, xs):
            if d[key] is None:
                continue
            fill = mix(tint, T.PANEL if d["trip"] else T.PAPER, .08 + .85 * d[key])
            c.box(x + 5, at, step - 10, 40, fill, 7)
            c.text(x + step / 2, at + 28, f"{round(d[key] * 100)}%", min(21, step * .3), ink_on(fill), "Bold", "ms")
    if any(known):
        c.text(PAD, y + 862, say("hits"), 22, T.SOFT, "Bold", fit=112)
        for share, d, x in zip(known, days, xs):
            came_true(c, x, y + 834, step, 40, share, T.PANEL if d["trip"] else T.PAPER, min(21, step * .3))
        c.text(PAD, bottom + 32, say("hits_what"), 19, T.DIM, fit=W - 2 * PAD)
        bottom += 22
    return c.jpeg(1440, bottom + 30)


def holiday(where, rows, days, today, most=12):
    """rows = vacation.compare(), the best first."""
    c = Canvas(W, 1800)
    end = date.fromisoformat(where["to"])
    c.text(PAD, 62, when(where, today).upper(), 28, T.SOFT, "Bold")
    go, other = vacation.advise(rows)

    def words(r):
        return f"{say('powder_days', n=number(r['powder']), days=len(days))}  ·  {say('drive', hours=round(r['spot']['hours']))}"

    if go and go["powder"] >= vacation.POOR:
        c.text(PAD - 3, 142, message.short(local(go["spot"])), 76, T.INK, "ExtraBold", fit=W - 2 * PAD)
        c.text(PAD, 192, words(go), 30, snow_colour(14), "Bold")
    else:
        c.text(PAD - 3, 142, say("holiday_poor"), 76, T.INK, "ExtraBold", fit=W - 2 * PAD)
        if go:
            c.text(PAD, 192, f"{message.short(local(go['spot']))}: {words(go)}", 28, T.SOFT, "Semibold", fit=W - 2 * PAD)
    y = 192
    if other and other["powder"] >= vacation.POOR:
        y += 42
        c.text(PAD, y, f"{say('near' if other['near'] else 'far')}: {message.short(local(other['spot']))}, {words(other)}", 26, T.SOFT, "Semibold", fit=W - 2 * PAD)
    notes = [say("trip_trend")] if (days[0] - today).days > 7 else []
    if days[-1] < end:
        notes.append(say("holiday_part", day=day_name(days[-1])))
    if notes:
        y += 40
        c.text(PAD, y, message.first_up(", ".join(notes)), 25, T.AMBER, "Semibold")

    # the best places, and never without the ones we recommend
    shown = rows[:most]
    shown += [r for r in (go, other) if r and r not in shown]
    left, right = PAD + 290, W - PAD - 300
    step, xs = columns(len(days), left, right)
    y += 42
    tag = min(22, step * .4)
    for day, x in zip(days, xs):
        c.text(x + step / 2, y + 16, weekday(day), tag, T.SOFT, "Bold", "ms")
        c.text(x + step / 2, y + 42, str(day.day), tag, T.SOFT, "Bold", "ms")
    for at, title in ((right + 120, say("snow_cm")), (right + 205, "°C"), (W - PAD, say("sun"))):
        c.text(at, y + 42, title, 20, T.DIM, "Bold", "rs")
    y += 60
    known = [rules.came_true((day - today).days) for day in days]
    if any(known):
        c.text(PAD, y + 24, say("hits"), 20, T.DIM, "Bold", fit=270)
        for share, x in zip(known, xs):
            came_true(c, x - (3 if step < 44 else 0), y + 2, step + (6 if step < 44 else 0), 30, share, T.PAPER, min(18, step * .38))
        y += 44
    for r in shown:
        chosen = r is go
        if chosen:
            c.box(PAD - 16, y - 2, W - 2 * PAD + 32, 56, T.PANEL, 10)
        weak = r["thin"] or r["closed"]
        c.text(PAD, y + 25, message.short(local(r["spot"])), 25, T.AMBER if weak else T.INK, "Bold" if chosen else "Semibold", fit=270)
        under = say("weak") if r["thin"] else f"{say('avalanche').lower()} 4+" if r["closed"] else say("drive", hours=round(r["spot"]["hours"]))
        c.text(PAD, y + 47, under, 17, T.WARN if r["closed"] else T.DIM, fit=270)
        for chance, x in zip(r["chances"], xs):
            fill = mix(snow_colour(14), T.PANEL, .06 + .9 * chance)
            c.box(x + 2, y + 5, step - 4, 42, fill, 7)
            if step >= 44:
                c.text(x + step / 2, y + 34, f"{round(chance * 100)}%", min(20, step * .3), ink_on(fill), "Bold", "ms")
        low, high = (message.cm(v) for v in r["snow"])
        c.text(right + 120, y + 35, low if low == high else f"{low}–{high}", 24, T.INK, "Semibold", "rs", fit=110)
        c.text(right + 205, y + 35, message.degrees(r["temp"]), 24, T.INK, "Semibold", "rs")
        c.text(W - PAD, y + 35, f"{round(r['sun'] * 100)}%", 24, T.INK, "Semibold", "rs")
        y += 58
    for words_ in [say("holiday_what", cm=vacation.FRESH_CM)] + ([say("hits_what")] if any(known) else []):
        y += 30
        c.text(PAD, y + 4, words_, 19, T.DIM, fit=W - 2 * PAD)
    return c.jpeg(1440, y + 28)
