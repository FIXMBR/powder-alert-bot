"""Where fresh snow falls, on top of the terrain. Needs Pillow and numpy."""
import json
import math
from functools import lru_cache

import numpy as np
from PIL import Image

from .draw import ASSETS, OVER, T, Canvas, ink_on, snow_colour
from .texts import say

# box = west, south, east, north. width = final pixels. An inset sits in the lower right corner of its map.
PANELS = {
    "near": {"box": (18.5, 48.74, 21.0, 49.88), "width": 1080, "zoom": 10, "step": (0.14, 0.10), "mask": (550, 900)},
    "bieszczady": {"box": (22.2, 48.97, 22.95, 49.30), "width": 270, "zoom": 10, "step": (0.18, 0.12), "mask": (500, 850)},
    "alps": {"box": (9.7, 45.8, 16.0, 48.05), "width": 1080, "zoom": 8, "step": (0.4, 0.28), "mask": (600, 1200)},
    "fagaras": {"box": (23.8, 45.25, 25.5, 45.95), "width": 270, "zoom": 9, "step": (0.4, 0.25), "mask": (700, 1200)},
}
MAPS = {"near": "bieszczady", "alps": "fagaras"}        # map: its inset
PLACES = {
    "near": [("Nowy Targ", 20.03, 49.48), ("Żywiec", 19.19, 49.69), ("Lipt. Mikuláš", 19.61, 49.08), ("Nowy Sącz", 20.70, 49.62)],
    "bieszczady": [], "fagaras": [],
    "alps": [("Innsbruck", 11.39, 47.27), ("Salzburg", 13.05, 47.80), ("Bolzano", 11.35, 46.50), ("Graz", 15.44, 47.07)],
}
TOP = 3000              # metres that count as white in the height files


def _mercator(lat):
    return math.degrees(math.asinh(math.tan(math.radians(lat))))


def size_of(panel):
    west, south, east, north = panel["box"]
    return panel["width"], round(panel["width"] * (_mercator(north) - _mercator(south)) / (east - west))


def project(panel, lon, lat):
    west, _, east, north = panel["box"]
    scale = panel["width"] / (east - west)
    return (lon - west) * scale, (_mercator(north) - _mercator(lat)) * scale


@lru_cache(maxsize=None)
def grid():
    return json.loads((ASSETS / "grid.json").read_text())


@lru_cache(maxsize=None)
def borders():
    return json.loads((ASSETS / "borders.json").read_text())


def _field(panel, points):
    """cm of snow for every pixel: a smooth surface through the points [(lat, lon, cm, weight)]."""
    width, height = size_of(panel)
    cols, rows = width // 6, height // 6
    x, y = np.meshgrid((np.arange(cols) + .5) * width / cols, (np.arange(rows) + .5) * height / rows)
    places = np.array([(*project(panel, lon, lat), cm, weight) for lat, lon, cm, weight in points])
    spread = panel["step"][0] * width / (panel["box"][2] - panel["box"][0]) * .7
    distance = (x[..., None] - places[:, 0]) ** 2 + (y[..., None] - places[:, 1]) ** 2
    distance -= distance.min(axis=-1, keepdims=True)            # far from every point the nearest one decides
    weights = np.exp(-distance / (2 * spread ** 2)) * places[:, 3]
    field = (weights * places[:, 2]).sum(axis=-1) / weights.sum(axis=-1)
    return np.asarray(Image.fromarray(field.astype("float32")).resize((width * OVER, height * OVER), Image.BICUBIC))


def draw_panel(name, points, spots):
    """The finished terrain with snow and labels as a Canvas."""
    panel = PANELS[name]
    height = np.asarray(Image.open(ASSETS / f"{name}_height.png")).astype("float32") * TOP / 255
    shade = np.asarray(Image.open(ASSETS / f"{name}_shade.png")).astype("float32") / 128
    tall = np.clip(height / 2200, 0, 1)[..., None]
    colour = np.array(T.GROUND[0], float) * (1 - tall) + np.array(T.GROUND[1], float) * tall
    known = [(*p, 1) for p in points] + [(s["lat"], s["lon"], s["cm"], 4) for s in spots if s["cm"] is not None]
    if known:
        cm = _field(panel, known)
        stops, colours = zip(*T.SNOW)
        snow = np.stack([np.interp(cm, stops, [c[i] for c in colours]) for i in range(3)], axis=-1)
        low, full = panel["mask"]
        cover = np.clip((height - low) / (full - low), 0, 1) * np.interp(cm, (2, 6, 14), (0, .55, .92))
        colour = colour * (1 - cover[..., None]) + snow * cover[..., None]
    relief = np.where(shade < 1, shade ** (1.2 if name in ("near", "bieszczady") else .9), 1 + (shade - 1) * .55)[..., None] ** T.RELIEF
    canvas = Canvas(0, 0, image=Image.fromarray(np.clip(colour * relief, 0, 255).astype("uint8")))

    for line in borders()[name]:
        canvas.line([project(panel, *p) for p in line], T.BORDER, 1.2)
    for words, lon, lat in PLACES[name]:
        x, y = project(panel, lon, lat)
        canvas.disc(x, y, 3, T.SOFT)
        canvas.text(x + 9, y, words, 18, T.SOFT, anchor="lm", halo=T.PAPER)
    inset = name in MAPS.values()
    for spot in sorted(spots, key=lambda s: s["cm"] or 0):
        x, y = project(panel, spot["lon"], spot["lat"])
        (dx, dy), r = spot["offset"], 27
        fill = snow_colour(spot["cm"]) if spot["cm"] is not None else T.NODATA
        canvas.disc(x, y, r + 4, T.AMBER if spot.get("weak") else T.RING)
        canvas.disc(x, y, r, fill)
        canvas.text(x, y, "?" if spot["cm"] is None else f"{spot['cm']:.0f}", 30, ink_on(fill), "ExtraBold", "mm")
        if inset:
            continue
        anchor = "lm" if dx > 0 else "rm" if dx < 0 else "ms" if dy < 0 else "mt"
        canvas.text(x + dx * (r + 12), y + dy * (r + 10), spot["name"], 25, T.INK, "Bold", anchor, halo=T.PAPER)
    return canvas


def picture(name, points, spots):
    """A map with its inset and the colour scale, as a Canvas. `points` and `spots` are dictionaries by panel."""
    main, corner = draw_panel(name, points[name], spots[name]), MAPS[name]
    (width, height), (w, h) = size_of(PANELS[name]), size_of(PANELS[corner])
    inset = draw_panel(corner, points[corner], spots[corner])
    x, y = width - w - 20, height - h - 20
    main.box(x - 3, y - 3, w + 6, h + 6, T.SOFT, 6)
    main.paste(inset.image, x, y)
    main.text(x + 12, y + 28, say(f"map_{corner}"), 20, T.INK, "Bold", halo=T.PAPER)
    scale(main, *((width - 420, 32) if name == "near" else (24, height - 50)), weak=any(s.get("weak") for s in spots[name] + spots[corner]))
    return main


def scale(canvas, x, y, width=330, weak=False):
    """The colours, and what the amber ring means if there is one."""
    canvas.box(x - 12, y - 14, width + 72, 84 if weak else 52, T.PAPER, 10)
    stops = [5, 10, 14, 20, 30, 50]
    for i in range(width):
        cm = float(np.interp(i / width, np.linspace(0, 1, len(stops)), stops))
        canvas.box(x + i, y - 4, 1.6, 12, snow_colour(cm))
    for i, cm in enumerate(stops):
        canvas.text(x + width * i / (len(stops) - 1), y + 28, str(cm), 16, T.SOFT, "Semibold", "ls" if i == 0 else "ms")
    canvas.text(x + width + 18, y + 28, "cm", 16, T.DIM)
    if weak:
        canvas.disc(x + 9, y + 50, 9, T.AMBER)
        canvas.disc(x + 9, y + 50, 6, T.PAPER)
        canvas.text(x + 26, y + 56, say("weak"), 17, T.SOFT, "Semibold")


def render(name, title, points, spots):
    """A map on its own, with a title, as JPEG bytes."""
    body = picture(name, points, spots)
    width, height = size_of(PANELS[name])
    canvas = Canvas(width, height + 112)
    canvas.text(28, 52, title, 36, T.INK, "Bold")
    canvas.paste(body.image, 0, 76)
    canvas.text(28, height + 101, say("map_credit"), 14, T.DIM)
    return canvas.jpeg(1440)
