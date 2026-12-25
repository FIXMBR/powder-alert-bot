#!/usr/bin/env bash
# Reproduces the backtest in RESEARCH.md. Research only, not the bot. Downloads are cached in ./data
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p data; cd data; mkdir -p imgw om term pl av
export PYTHONPATH=..
T=https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_meteorologiczne/terminowe/synop
for y in 2023 2024 2025; do for s in 650 510; do [ -s term/${y}_$s.zip ] || curl -sfo term/${y}_$s.zip $T/$y/${y}_${s}_s.zip; done; done
for m in 01 02 03 04 05 10 11; do [ -s term/2026_$m.zip ] || curl -sfo term/2026_$m.zip $T/2026/2026_${m}_s.zip; done
find om pl av -size 0 -delete          # drop downloads cut off by rate limits; rerun to fill gaps
for s in get pl av sim fin wind alps; do echo "=== $s"; python3 ../$s.py; done
echo "=== lead"; python3 ../lead.py get
