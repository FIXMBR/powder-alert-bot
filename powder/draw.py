"""Drawing tools shared by the map and the poster. Needs Pillow and numpy.

Everything is drawn at twice the size and scaled down at the end, which keeps edges smooth.
"""
import io
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parent.parent / "assets"
OVER = 2                        # drawing scale
NIGHT, PANEL, LINE = (13, 20, 32), (22, 32, 48), (44, 58, 80)
WHITE, SOFT, DIM = (244, 248, 253), (176, 190, 209), (122, 138, 162)
RED, AMBER = (232, 62, 52), (250, 186, 60)
LEVELS = {1: (126, 200, 90), 2: (250, 220, 60), 3: (250, 150, 45), 4: RED, 5: (150, 20, 40)}
# cm of fresh snow and its colour; everything between is blended
SNOW = ((0, (28, 52, 88)), (5, (36, 84, 150)), (10, (44, 124, 214)), (14, (62, 172, 246)), (20, (150, 224, 255)), (30, (246, 242, 255)), (50, (255, 104, 172)))


def snow_colour(cm):
    stops, colours = zip(*SNOW)
    return tuple(round(float(np.interp(cm, stops, [c[i] for c in colours]))) for i in range(3))


def ink_on(rgb):
    return NIGHT if .3 * rgb[0] + .59 * rgb[1] + .11 * rgb[2] > 135 else WHITE


@lru_cache(maxsize=None)
def font(size, weight="Regular"):
    return ImageFont.truetype(str(ASSETS / f"OpenSans-{weight}.ttf"), round(size * OVER))


class Canvas:
    """A picture addressed in final pixels."""

    def __init__(self, width, height, fill=NIGHT, image=None):
        self.image = image or Image.new("RGB", (round(width * OVER), round(height * OVER)), fill)
        self.draw = ImageDraw.Draw(self.image)

    @staticmethod
    def _s(numbers):
        return [n * OVER for n in numbers]

    def width_of(self, words, size, weight="Regular"):
        return font(size, weight).getlength(words) / OVER

    def text(self, x, y, words, size, fill=WHITE, weight="Regular", anchor="ls", halo=None, fit=None):
        """anchor 'ls' = left end of the baseline. fit = widest it may get. Returns the width used."""
        while fit and size > 14 and self.width_of(words, size, weight) > fit:
            size -= 1
        extra = {"stroke_width": round(size * OVER / 7), "stroke_fill": halo} if halo else {}
        self.draw.text(self._s((x, y)), words, font=font(size, weight), fill=fill, anchor=anchor, **extra)
        return self.width_of(words, size, weight)

    def box(self, x, y, w, h, fill, radius=0):
        self.draw.rounded_rectangle(self._s((x, y, x + w, y + h)), radius * OVER, fill=fill)

    def line(self, points, fill, width):
        self.draw.line([tuple(self._s(p)) for p in points], fill=fill, width=max(1, round(width * OVER)), joint="curve")

    def disc(self, x, y, r, fill):
        self.draw.ellipse(self._s((x - r, y - r, x + r, y + r)), fill=fill)

    def arc(self, x, y, r, start, end, fill, width):
        self.draw.arc(self._s((x - r, y - r, x + r, y + r)), start, end, fill=fill, width=round(width * OVER))

    def slice(self, x, y, r, start, end, fill, edge):
        self.draw.pieslice(self._s((x - r, y - r, x + r, y + r)), start, end, fill=fill, outline=edge, width=round(2.5 * OVER))

    def arrow(self, x, y, size, degrees, fill):
        """Points where the wind goes; `degrees` is where it comes from."""
        a = math.radians(degrees + 180)
        dx, dy = math.sin(a), -math.cos(a)
        shape = [(0, -1), (.62, .8), (0, .42), (-.62, .8)]
        self.draw.polygon([tuple(self._s((x + size * (-dy * px - dx * py), y + size * (dx * px - dy * py)))) for px, py in shape], fill=fill)

    def paste(self, image, x, y):
        self.image.paste(image, (round(x * OVER), round(y * OVER)))

    def jpeg(self, width, height=None):
        """Cut to `height` final pixels and scaled to `width` on the way out."""
        image = self.image if height is None else self.image.crop((0, 0, self.image.width, round(height * OVER)))
        image = image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
        out = io.BytesIO()
        image.save(out, "JPEG", quality=93, subsampling=0)
        return out.getvalue()


def sky(canvas, x, y, kind, r):
    """A small weather sign: sunny, partly cloudy, cloudy, snowfall or rain."""
    cloud = (196, 208, 224)
    if kind in ("sunny", "partly cloudy"):
        cx, cy, q = (x, y, r) if kind == "sunny" else (x + r * .35, y - r * .3, r * .72)
        for i in range(8):
            a = math.pi * i / 4
            canvas.line([(cx + math.cos(a) * q * .74, cy + math.sin(a) * q * .74), (cx + math.cos(a) * q, cy + math.sin(a) * q)], AMBER, r * .11)
        canvas.disc(cx, cy, q * .54, AMBER)
    if kind != "sunny":
        up = r * .22 if kind in ("snowfall", "rain") else 0
        for dx, dy, q in ((-.48, .2, .36), (-.05, -.08, .5), (.48, .16, .4)):
            canvas.disc(x + r * dx, y + r * dy - up, r * q, cloud)
        canvas.box(x - r * .5, y + r * .1 - up, r, r * .46, cloud, r * .2)
    if kind == "snowfall":
        for dx, dy in ((-.45, .62), (0, .8), (.45, .62)):
            canvas.disc(x + r * dx, y + r * dy, r * .1, (120, 196, 255))
    if kind == "rain":
        for dx in (-.4, 0, .4):
            canvas.line([(x + r * dx, y + r * .5), (x + r * (dx - .12), y + r * .88)], (120, 196, 255), r * .1)


def darken(png):
    """A chart drawn on white paper, turned dark like the poster: greys and pale tints flip, strong colours stay."""
    rgba = Image.open(io.BytesIO(png)).convert("RGBA")
    paper = Image.new("RGBA", rgba.size, "white")
    paper.alpha_composite(rgba)
    a = np.asarray(paper.convert("RGB")).astype(float)
    light = (a @ np.array((.299, .587, .114)))[..., None]
    strength = (a.max(-1) - a.min(-1))[..., None]
    ink = np.clip((250 - light) / 250, 0, 1)                    # white paper 0, black ink 1
    back, front = np.array(NIGHT, float), np.array(WHITE, float)
    flipped = back + (front - back) * ink + (a - light) * .45
    strong = np.clip((strength - 50) / 110, 0, 1)               # gradual, or letters get ragged edges
    lifted = a + np.clip(95 - light, 0, None) * .55             # dark red and dark blue would drown
    out = Image.fromarray(np.clip(flipped * (1 - strong) + lifted * strong, 0, 255).astype(np.uint8))
    data = io.BytesIO()
    out.save(data, "PNG", optimize=True)
    return data.getvalue()
