"""python -m powder.compare: which forecast is best on Kasprowy, from the bot's own log."""
from datetime import date, timedelta

from .__main__ import read_log
from .rules import CM_PER_MM


def main():
    log = read_log()
    observed = {}
    for entry in log:
        for day, values in entry["observed"].items():
            observed.setdefault(day, {}).update({k: v for k, v in values.items() if v is not None})
    checks = (("snow", "snow_mm", "rise_cm", "cm"), ("wind", "wind", "wind", "km/h"),
              ("wind at 800 hPa", "wind_800", "wind", "km/h"), ("temperature", "temp", "temp", "°C"))
    for ahead in ("1", "2", "3"):
        print(f"\n=== {ahead} day(s) ahead ===")
        for title, predicted, measured, unit in checks:
            pairs = {}
            for entry in log:
                seen = observed.get(str(date.fromisoformat(entry["date"]) + timedelta(days=int(ahead))), {}).get(measured)
                sources = entry["forecast"].get(ahead, {})
                if seen is None:
                    continue
                for source, values in sources.items():
                    value = values.get(predicted)
                    if value is not None:
                        pairs.setdefault(source, {})[entry["date"]] = (value * (CM_PER_MM if predicted == "snow_mm" else 1), seen)
            if not pairs:
                continue
            common = set.intersection(*(set(p) for p in pairs.values()))    # same days for everybody
            print(f"{title} ({len(common)} days)")
            for source, days in sorted(pairs.items()):
                both = [days[d] for d in common]
                if not both:
                    continue
                error = sum(abs(p - o) for p, o in both) / len(both)
                total = sum(p for p, _ in both)
                # wind has a steady offset, so also score it after one scale factor (fitted on the same days)
                scale = sum(o for _, o in both) / total if total else 0
                scaled = sum(abs(p * scale - o) for p, o in both) / len(both)
                print(f"  {source:15} average error {error:5.1f} {unit}"
                      + (f", {scaled:5.1f} after scaling by {scale:.2f}" if "wind" in predicted else ""))
    print("\nFewer than about 30 days says little, and snow needs several storms.")


if __name__ == "__main__":
    main()
