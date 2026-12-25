"""Builds the terrain files in assets/ once. The daily bot only reads them.

Terrain: AWS Terrain Tiles. Borders: Eurostat GISCO, (c) EuroGeographics.
"""
import io
import json
import math
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from powder.draw import ASSETS, OVER                            # noqa: E402
from powder.map import PANELS, TOP, project, size_of            # noqa: E402

TILES = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{}/{}/{}.png"
BORDERS = "https://gisco-services.ec.europa.eu/distribution/v2/countries/geojson/CNTR_BN_01M_2024_4326.geojson"


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "powder-basemap"}), timeout=400).read()


def terrain(box, zoom):
    west, south, east, north = box
    n = 256 * 2 ** zoom

    def pixel(lon, lat):
        return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    x0, y0 = pixel(west, north)
    x1, y1 = pixel(east, south)
    tiles = [(tx, ty) for tx in range(int(x0) // 256, int(x1) // 256 + 1) for ty in range(int(y0) // 256, int(y1) // 256 + 1)]
    canvas = np.zeros(((int(y1) // 256 - int(y0) // 256 + 1) * 256, (int(x1) // 256 - int(x0) // 256 + 1) * 256))
    with ThreadPoolExecutor(8) as pool:
        for (tx, ty), raw in zip(tiles, pool.map(lambda t: get(TILES.format(zoom, *t)), tiles)):
            rgb = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB")).astype(float)
            oy, ox = (ty - int(y0) // 256) * 256, (tx - int(x0) // 256) * 256
            canvas[oy:oy + 256, ox:ox + 256] = rgb[..., 0] * 256 + rgb[..., 1] + rgb[..., 2] / 256 - 32768
    left, top = x0 - int(x0) // 256 * 256, y0 - int(y0) // 256 * 256
    return canvas[int(top):int(top + y1 - y0), int(left):int(left + x1 - x0)]


def hillshade(height, metres):
    """Light from the north-west with softer light from its sides. 1 = flat ground."""
    dy, dx = np.gradient(height, metres)
    slope = np.sqrt(1 + (dx * 2.2) ** 2 + (dy * 2.2) ** 2)
    total = 0
    for azimuth, share in ((315, .6), (270, .2), (0, .2)):
        a, up = math.radians(azimuth), math.radians(42)
        light = (math.sin(up) - math.cos(up) * 2.2 * (dx * math.sin(a) - dy * math.cos(a))) / slope
        total = total + share * np.clip(light, 0, None)
    return total / math.sin(math.radians(42))


def clip(line, panel):
    """The parts of a border line that touch the map."""
    width, height = size_of(panel)
    part, out = [], []
    for lon, lat, *_ in line:
        x, y = project(panel, lon, lat)
        if -60 < x < width + 60 and -60 < y < height + 60:
            part.append([round(lon, 4), round(lat, 4)])
        elif part:
            out.append(part)
            part = []
    return [p for p in out + [part] if len(p) > 1]


def main():
    lines = []
    for f in json.loads(get(BORDERS))["features"]:
        g = f["geometry"]
        lines += g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
    grid, border = {}, {}
    for name, panel in PANELS.items():
        width, tall = size_of(panel)
        west, south, east, north = panel["box"]
        height = np.asarray(Image.fromarray(terrain(panel["box"], panel["zoom"]).astype("float32")).resize((width * OVER, tall * OVER), Image.LANCZOS))
        metres = (east - west) * 111320 * math.cos(math.radians((south + north) / 2)) / (width * OVER)
        shade = hillshade(height, metres * (1 if panel["zoom"] >= 9 else .6))
        Image.fromarray(np.clip(height / TOP * 255, 0, 255).astype("uint8")).save(ASSETS / f"{name}_height.png", optimize=True)
        Image.fromarray(np.clip(shade * 128, 0, 255).astype("uint8")).save(ASSETS / f"{name}_shade.png", optimize=True)
        border[name] = [p for line in lines for p in clip(line, panel)]

        # forecast points: only cells with real mountains in them, at the height of the upper slopes
        step_x, step_y = panel["step"]
        grid[name] = []
        for i in range(math.ceil((east - west) / step_x)):
            for j in range(math.ceil((north - south) / step_y)):
                lon, lat = west + (i + .5) * step_x, south + (j + .5) * step_y
                xa, ya = project(panel, lon - step_x / 2, lat + step_y / 2)
                xb, yb = project(panel, lon + step_x / 2, lat - step_y / 2)
                cell = height[max(0, int(ya * OVER)):int(yb * OVER), max(0, int(xa * OVER)):int(xb * OVER)]
                if cell.size and np.percentile(cell, 95) > panel["mask"][1]:
                    grid[name].append([round(lat, 3), round(lon, 3), int(np.percentile(cell, 95))])
        print(name, (width, tall), len(grid[name]), "forecast points")
    (ASSETS / "grid.json").write_text(json.dumps(grid))
    (ASSETS / "borders.json").write_text(json.dumps(border))


if __name__ == "__main__":
    main()
