# Powder Alert — research notes (updated 2026-12-25)

The bot is in `powder/`, see `README.md`. This file is the reasoning behind it. Endpoints marked ✅ were fetched live on 2026-12-24/25. The backtest is in `research/backtest/` (`./run.sh`).

## 0. Decisions so far
- Home base: **Kraków**. Weekdays are fine. Alps and Romania only when really good.
- Spots: Tatras (well known), Pilsko and Bieszczady are welcome.
- Notifications: **Telegram**, in **English**. Style: **daily digest + separate loud alert**.
- Loud alert at 14 cm; alerts at avalanche level 3 are fine if clearly marked. The user has a mountaineering club card.
- Trips: about a week of notice (read from "a week I think"; could also mean a week-long trip).
- Hosting: **GitHub Actions cron**, **morning run** about *tomorrow* and the days after. The user reads the avalanche bulletin themselves the evening before.
- Meteoblue: the user has a free API key (1 year). It lives in `.env` (git-ignored); on GitHub it must be an Actions secret.

## 1. How the bot would work

```
every morning, ~08:30 Kraków time (IMGW snow is read at 07:00; when it is published still has to be checked)
  ├─ Open-Meteo, 3 models   → screen all spots, next 3 days (free)
  ├─ IMGW / SHMÚ            → what has really fallen, base depth, real wind
  ├─ meteoblue              → second opinion for the main spots + snow chart on alert days
  ├─ TOPR / laviny.sk / EAWS → danger level shown next to each spot
  └─ Telegram               → digest every day; loud alert when the rule below fires
```

### Alert rule, as backtested on Kasprowy (section 3)
`expected fresh = depth rise measured in the last 24 h + 0.73 cm per mm of frozen precipitation forecast for the next 24 h (mean of ICON, ECMWF, GFS)`

| Level | Rule | Treatment |
|---|---|---|
| Worth a look (digest) | expected fresh ≥ 10 cm, stays ≤ 0 °C, base ≥ 45 cm | highlighted line |
| **Loud alert** | expected fresh ≥ 14 cm, same conditions | separate message |
| Wind | not a veto; label calm / some wind / windy / stormy, plus which slopes get the drifts | see section 3 |
| **Jackpot** | Tatras, expected ≥ 10 cm, 54 h mean wind ≤ 20 km/h | the biggest alert |
| Avalanche danger 3 | still alerts, with the level in the first line | a powder day is not a safe day |
| Avalanche danger 4–5 | no "go" alert; "big snow, wait" message instead | |
| Alps / Romania | ≥ 40 cm in 72 h in the forecast | about 0–2 storms per winter per spot |

Base depth of 45 cm is for Kasprowy only. For grass ridges (~30 cm) and dwarf pine on Pilsko (~60 cm) the numbers are estimates that have not been tested.

## 2. Data sources

### Weather forecast
| Source | Endpoint | Notes |
|---|---|---|
| **Open-Meteo** ✅ | `https://api.open-meteo.com/v1/forecast?latitude=49.232&longitude=19.982&elevation=1987&hourly=temperature_2m,snowfall,snow_depth,freezing_level_height,wind_speed_10m,wind_direction_10m,wind_gusts_10m,precipitation&models=icon_seamless&timezone=Europe/Warsaw&forecast_days=3` | Free, no key, non-commercial use under 10k calls/day, CC-BY. Use the `elevation=` param to downscale to the summit. `icon_d2` doesn't cover the Tatras. ECMWF returns no freezing level. Multi-model and ensemble APIs work (ensembles give an uncertainty measure). |
| **Meteoblue** ✅ | `https://my.meteoblue.com/packages/basic-1h,basic-day?lat=..&lon=..&asl=1987&format=json&apikey=..` | See section 2a. |

**Open-Meteo wind warning:** `wind_speed_10m` is about a third of the real wind on Kasprowy, even with `elevation=`. Use `wind_speed_800hPa`.

### Snow observations
| Source | Endpoint | Notes |
|---|---|---|
| **IMGW hydro-back** ✅ | `GET https://hydro-back.imgw.pl/station/meteo/data2?id=349190650` with header `Referer: https://hydro.imgw.pl/` | **The endpoint behind the page you use.** Gives daily (06 UTC) series: `snowCoverSize` (snow depth, cm), `newSnowSize` (cm), `waterLevelInSnow` (SWE, mm), `precip` (mm). Kasprowy today: 54 cm depth, +10 cm on 23 Dec. Undocumented; returns 403 without the Referer. |
| IMGW hydro-back hourly ✅ | `/station/meteo/data?id=349190650&hoursInterval=73`, `/station/meteo/status?id=…` | Hourly temperature, humidity and wind. |
| IMGW public API ✅ | `https://danepubliczne.imgw.pl/api/data/meteo/id/349190650` | Official and stable, but **no snow fields**. |
| SHMÚ open data ✅ | `https://opendata.shmu.sk/meteorology/climate/now/data/YYYYMMDD/aws1min - YYYY-MM-DD HH-MM-00.json` | Slovak stations, 1-minute data, CC-BY. Snow depth field is `sneh_pokr`. 11930 = Lomnický štít, 11916 = Chopok (IDs still to confirm). |

More Polish IMGW stations to find IDs for: Hala Gąsienicowa, Dolina Pięciu Stawów, Zakopane, Śnieżka, Babia Góra (if it exists), Bieszczady. The station list is at `hydro-back.imgw.pl/list/meteo`.

**hydro-back caveat:** the server refuses requests that do not come from IMGW's own site, and the bot only gets in by sending that header. It is undocumented, so keep it to a few requests a day, ask IMGW whether this use is OK, and don't depend on it alone. Whether it answers GitHub's servers is untested. IMGW's official archive (used for the backtest) has the same data but arrives about a month late.

### Avalanche bulletins
| Source | Endpoint | Notes |
|---|---|---|
| **TOPR** ✅ | `https://lawiny.topr.pl/wp-content/uploads/caaml/caaml_pl_YYYY-MM-DD.json` (`caaml_en_` too) | CAAML-like JSON with danger by elevation, problems and aspects. **Published in the evening (~17:30)**, valid until the next evening; the filename uses the publication date. Undocumented URL; timestamps are non-standard. |
| **SLP HZS (Slovakia)** ✅ | `https://static.laviny.sk/bulletins/latest/SK_sk_CAAMLv6_2022.json` | Official CAAMLv6 (ALBINA). Regions SK-01…08: High Tatras E/W, Western Tatras, Low Tatras E/W, Veľká Fatra, Malá Fatra ×2. Published in the morning (~07:40 local). |
| **EAWS aggregator** ✅ | `https://static.avalanche.report/eaws_bulletins/YYYY-MM-DD/YYYY-MM-DD-<ID>.json` and the combined `YYYY-MM-DD.ratings.json` | One place for PL (GOPR: Karkonosze, Babia Góra, Bieszczady), PL-12 (TOPR), CZ, SK, AT-02…08, CH, IT, SI, RO, UA… Unofficial: no SLA, and it can lag the source by a day. Region polygons: `regions.avalanches.org/micro-regions/<CC>_micro-regions.geojson.json`. |
| Euregio, Austrian provinces, SLF | `avalanche.report/bulletins/latest/EUREGIO_en_CAAMLv6.json`, `static.at-0N.lawinen-warnung.eu/bulletins/latest/AT-0N_en_CAAMLv6.json`, `aws.slf.ch/api/bulletin/caaml/en/json` | Official; use them for Tier 3 if the aggregator is unreliable. |

## 2a. Meteoblue: what the free key can do (tested with the key)

| Package | Credits per spot | Useful for |
|---|---|---|
| `basic-1h,basic-day` ✅ | 8,000 | 7 days: temperature, precipitation, `snowfraction`, probability, `predictability` (%) |
| `clouds-day` ✅ | 4,000 | sunshine minutes, fog, visibility: "is tomorrow bluebird?" |
| `trend-day` ✅ | 8,000 | 14 days with spread: early hint for Alps/Romania |
| `images/meteogram_extended` ✅ | 16,000 (listed) | 7 days with wind speed and gusts as curves; the daily chart since 25 Dec 2026 |
| `images/meteogram_snow` ✅ | 16,000 (listed) | the snow chart as a PNG, can go straight into Telegram |
| `snowice-*`, `multimodel-*` ❌ | – | 403: paid plans only |

- **Budget:** 10 M credits for the year. The dashboard shows "0 of 10 m" under *today*, but the docs say 10 M in total, so plan for the total.
- **Plan (built):** Kasprowy every day (8,000), four more spots only when ≥ 8 cm is expected, one chart per loud alert. Normally about 1 M from now to 30 April, plus up to 48,000 extra per snowy day. Hard limits: 60,000 a day, 9 M in total.
- **Don't use its modelled snow depth:** the chart shows about 100 cm on Kasprowy; IMGW measured 54 cm.
- **No past forecasts on the free plan,** so meteoblue could not be backtested. Log it from now on and compare in spring.
- Free use is non-commercial; meteoblue asks for a link back.

## 3. Backtest: three winters on Kasprowy

402 days (late Jan–Apr 2024, Dec–Apr 2024/25, Dec–Apr 2025/26). Forecasts are as issued about 24 h ahead (Open-Meteo previous-runs archive), compared with IMGW snow depth at 07:00.

**How often is it good?** Fresh snow over 48 h, stayed below freezing, base ≥ 50 cm:
- ≥ 10 cm: 43 days in total
- ≥ 20 cm: 12 days, in only 5 storms: none in early 2024, four in 2024/25, one long one in 2025/26 (27 Mar–2 Apr, up to 52 cm in 48 h)

| Rule | Alerts | Result |
|---|---|---|
| expected ≥ 10 cm | 39 days, 20 storms | caught 31 of 43 days with ≥ 10 cm; of the other 8, six had 4–9 cm and two had ≥ 10 cm but warmed up or had a thin base |
| expected ≥ 14 cm (loud) | 20 days, 10 storms | caught 11 of 12 days with ≥ 20 cm; 15 of 20 alerts had ≥ 14 cm |

**Read these numbers with care (added in the audit, `audit.py`).** The 48 h total is half measured: on days with expected ≥ 14 cm, 63 % of it was already on the ground that morning, and on 10 of 23 such days 14 cm were there already. The forecast half alone is much weaker: of 24 days with ≥ 10 cm of *new* snow in the next 24 h it saw 9. When it does forecast 10 cm, it is mostly right (9 of 14, and only once was there less than half).

**Missed:** 18 March 2025, 20 cm fell and only ~4 cm was expected.

**Wind.** Measured mean 23 km/h. Forecast 10 m wind: 7–8 km/h. Forecast 800 hPa wind (ICON): 20 km/h, and it caught 30 of 64 windy days (≥ 35 km/h); 10 m wind caught none. A strict wind veto (10 m/s, estimated from forecast gusts) would have cut catches of ≥ 10 cm days from 31 to 24. So wind is a label, not a filter.

**How often the forecast comes true, by days ahead** (`lead.py`, 25 Dec 2026). 48 h totals, three models averaged, ~400 mornings. When the forecast said ≥ 10 cm:

| days ahead | times said | ≥ 10 cm fell | under 4 cm fell | of the 54 real 10 cm days it saw | temperature miss |
|---|---|---|---|---|---|
| 1 | 34 | 68 % | 6 % | 43 % | 1.4° |
| 2 | 37 | 70 % | 8 % | 48 % | 1.4° |
| 3 | 31 | 55 % | 13 % | 31 % | 1.4° |
| 4 | 32 | 59 % | 16 % | 35 % | 1.5° |
| 5 | 30 | 37 % | 20 % | 20 % | 1.9° |
| 6 | 17 | 41 % | 24 % | 13 % | 2.1° |
| 7 | 24 | 38 % | 42 % | 17 % | 2.4° |

Any winter day: 12 %. The bot shows 70 / 57 / 38 % for 1–2, 3–4 and 5–7 days. Small samples, Kasprowy only. Older ensemble runs are not archived for free, so beyond a week nothing is known yet; the bot logs its odds for 2 to 14 days every morning (`odds_10cm`).

**Two days ahead** (`lead2.py`): expected ≥ 12 cm gave 20 heads-ups and caught 9 of the 12 big days; 2 of the 20 had under 7 cm.

**Avalanche danger (TOPR).** Level 3+ on 36 of 400 days overall, but on 16 of 43 good days and **8 of 12 big days**. Blocking at 3 would remove most of the best days, so the level has to be prominent instead.

**Limits.** Small sample; thresholds were chosen after seeing all three winters, so expect somewhat worse results live. Depth rise under-counts fresh snow (settling, wind). Only Kasprowy was tested: nothing here proves the rule for Pilsko, Bieszczady, Slovakia or the Alps.

**Pilsko and Bieszczady: base is the bottleneck.** Days with ≥ 30 cm on the ground, Dec–Mar, for 2023/24, 2024/25, 2025/26: Cisna 18 / 1 / 18, Korbielów 7 / 0 / 2 (2023/24 has some gaps). These are valley stations; the ridges hold more, but nobody publishes a measurement up there that I found.

**Big storms elsewhere** (forecast ≥ 40 cm in 72 h, Dec–mid-Apr, same three winters): Hochschwab 1/1/0, Dachstein 1/1/1, Arlberg 1/0/1, Julian Alps 2/1/1, Făgăraș 1/0/1, Rodna, Gastein and Zillertal none. Model data only.

### Better thaw check (`thaw.py`, `gate.py`)
Replaying 27 March 2026 showed the bot leaving Kasprowy out of its biggest day: ICON forecast up to +3 °C, the station stayed below −1 °C. The rule now asks ECMWF whether it will thaw, with ICON as a stand-in. Of 53 days with 10+ cm it keeps 48 of the 49 cold ones and lets through none of the 4 thaws (ICON as used before: 44 and 0; these counts are for a 0.1 °C correction, the bot uses 0.5).

| Same 402 days | Alerts | Caught | Thawed anyway |
|---|---|---|---|
| expected ≥ 10 cm, ICON (before) | 39 | 31 of 43 | 0 |
| expected ≥ 10 cm, ECMWF (now) | 44 | 35 of 43 | 1 |
| expected ≥ 14 cm, ICON (before) | 20 | 11 of 12 days with 20+ cm | 0 |
| expected ≥ 14 cm, ECMWF (now) | 22 | 11 of 12 | 1 |

The tables above were made with the ICON check. Temperatures in the report are now the mean of ICON (about 1 °C too warm) and ECMWF (about 1 °C too cold).

### Powder without wind (`calm.py`)
Mean wind over the 54 h around the storm (two days before, to noon on the day). All days: median 23 km/h.

- 14+ cm with a mean of 20 km/h or less: **6 of 402 days** in three winters, out of 25 days with 14+ cm. For 20+ cm: 1 of 12 days.
- **Jackpot rule:** expected ≥ 10 cm and wind estimate ≤ 20 km/h (measured for the past day; surface wind of three models a day ahead, scaled to the station). It gave 6 alerts, all 6 right: 12–16 cm, 10–19 km/h. It missed 11 other calm days with 10+ cm.
- The scale factors and the limit were chosen on the same three winters, so expect some misses live.

### Away from Kasprowy (`places.py`, `standins.py`, `chopok.py`, 25 Dec 2026)
Same formula and limits, measured snow included, two winters (Jan–Apr 2025, Dec 2025–Apr 2026):

| | Alerts at 14 cm | Right | 20+ cm days caught | 10+ cm days caught at 10 cm |
|---|---|---|---|---|
| Chopok (2005 m, SHMÚ daily data) | 8 | 8 | 5 of 6 | 11 of 14 |
| Lysá hora (1322 m, ČHMÚ), like Skrzyczne | 6 | 6 | 6 of 8 | 9 of 10 |

- **Chopok live:** its snow readings are published months late. Its base follows Kasprowy: both agree on 45 cm on 94 % of 269 days, and with 60 cm at Kasprowy Chopok never had under 45. For the last day's snow the bot takes the mean of Kasprowy's reading and the models. That is clearly weaker: at 10 cm 9 alerts, 6 right, 6 of 14 caught; at 14 cm 3 alerts, 2 right, 2 of 11 caught.
- **Rain gauges as snow meters:** 0.73 cm per mm in frost, against real depth: Kasprowy 1.1 cm off on average (65 of 68 days with 7+ cm seen), Śnieżka 0.7 (34 of 35), Hala Gąsienicowa 1.9 (31 of 39). Used at Turbacz and Połonina Wetlińska, which measure rain, temperature and wind but no snow.
- **Tatry Wysokie** now use Dolina Pięciu Stawów (1674 m, daily snow). Skalnaté pleso, used before, never had more than 51 cm in two winters, so its 45 cm limit would have blocked nearly every alert.
- **Skrzyczne and Pilsko** take the base from Lysá hora (two days late, 45 and 60 km away) instead of valleys. Not verified: nobody measures snow up there.
- **Malá and Veľká Fatra:** no station at mountain height in any open source (Martin 411 m, Oravská Lesná 780 m). They stay unknown.
- **Top alert (`top.py`):** 14 cm without wind or 30 cm with at most 30 km/h fired on 5 of 402 days: 14 Mar, 22 and 26 Apr 2024, 28 and 29 Mar 2026. Measured: 15, 13, 16, 52 and 29 cm.

### One Tatra alert or many?
Forecast 48 h snow, two winters: Kasprowy, Kondratowa and Pięć Stawów correlate at 0.99–1.00, Chochołowska with Roháče at 1.00. On snowy days Žiarska and Studené doliny differ from Kasprowy by about 5 cm. The bot therefore uses three areas: Kasprowy, West Tatras (point near Chochołowska/Roháče) and High Tatras (Studené doliny).

## 3a. Meteoblue against the others on Kasprowy, 20–24 Dec 2026

Only five days and one weather pattern, so this is a hint, not a result. The meteoblue values for past days may also have been corrected with measurements afterwards, which would flatter it. Cost: 24,000 credits.

| Wind, hourly | Mean (station: 27.6 km/h) | Follows the ups and downs (1 = perfect) | Average error |
|---|---|---|---|
| meteoblue, 80 m | 18.7 | 0.94 | 10.5 |
| meteoblue, surface | 14.2 | 0.92 | 13.6 |
| GFS 800 hPa | 22.4 | 0.89 | 8.0 |
| ICON 800 hPa | 20.6 | 0.87 | 9.6 |
| ICON / ECMWF / GFS surface | 8–11 | 0.87–0.92 | 17–20 |

- **Wind:** meteoblue is clearly the best *surface* wind but still reads about half of the real speed. Summit-level wind from the free models is closer. After one correction factor each (fitted on three days, scored on two) all of them land at 7–10 km/h error.
- **Snow (as precipitation, four days):** station 40.9 mm; meteoblue 23.5, ICON 41.9, ECMWF 21.3, GFS 26.8 (free models as forecast a day ahead). Average daily error 4.4–4.9 mm for all four: no winner.
- **Now automatic:** the bot logs every source against the station each day. `python3 -m powder.compare` shows the score. If meteoblue wins over 30+ days and several storms, put it into the rule.

## 4. Spots to monitor

The full research list. The bot groups the Tatra spots into three areas, see `spots.json`.

Coordinates are approximate (±0.01°); "?" = unverified.

### Local: in the digest every day
| Spot | Lat, Lon | Top (m) | Legal line | Bulletin |
|---|---|---|---|---|
| Kasprowy: Goryczkowa / Gąsienicowa | 49.232, 19.982 | 1987 | ski routes and pistes; Goryczkowa piste also when the lift is closed | TOPR |
| Kondratowa → Kopa Kondracka | 49.236?, 19.932? | 2005 | marked trails | TOPR |
| Chochołowska → Rakoń / Wołowiec | 49.207, 19.763 | 2064 | marked trails; Grześ–Rakoń closed dusk–08:00 from 1 March | TOPR |
| Pięć Stawów → Kozi Wierch / Szpiglasowa | 49.213, 20.047 | 2291 | marked trails; Świstówka closed 1 Dec–15 May | TOPR |
| Pilsko | 49.545, 19.319 | 1557 | no ban found, not confirmed | none dedicated (Babia Góra is nearest) |
| Bieszczady: Tarnica, Wetlińska, Caryńska, Mała Rawka | 49.075, 22.727 | 1346 | official descent corridors only | GOPR PL-03 |

### Slovakia: shown when good
| Spot | Lat, Lon | Top (m) | Start point in the decree | Bulletin |
|---|---|---|---|---|
| Žiarska dolina (Baníkov–Smrek–Baranec) | 49.157?, 19.715? | 2185 | Žiarska chata | SK Western Tatras |
| Roháče: Zelená dolina, Salatínska dolina | 49.20?, 19.73? | 2178 | Adamcuľa / Spálená top station | SK Western Tatras |
| Červenec | ? | ? | Penzión Ďumbier | SK Western Tatras |
| Mengusovská dolina | 49.16?, 20.07? | 2300 | Popradské pleso | SK High Tatras |
| Mlynická dolina | 49.16?, 20.04? | 2200 | Štrbské Pleso / Chata pod Soliskom | SK High Tatras |
| Studené doliny – Zelené pleso – Skalnaté pleso | 49.195, 20.213 | 2400 | Starolesnianska poľana, Chata pri Zelenom plese, Skalnaté pleso | SK High Tatras |
| Low Tatras: Chopok / Ďumbier | 48.943, 19.590 | 2043 | marked corridors and NAPANT zones | SK Low Tatras |
| Malá Fatra, Veľká Fatra | 49.190, 19.031 / 48.89?, 19.07? | 1709 / 1592 | not checked | SK Fatras |

### Trips: only ≥ 40 cm in 72 h
Hochschwab, Dachstein, Arlberg, Julian Alps, Făgăraș. Low priority: Gastein, Zillertal, Stubai/Ötztal, Rodna. Off the list for now: Babia Góra, Turbacz, Karkonosze, Jeseníky, Belianske Tatry (closed), Ukraine (war).

## 4a. Where Polish freeriders go (researched 2026-12-25)

| Place | What riders say | Rules | In the bot |
|---|---|---|---|
| Skrzyczne, Małe Skrzyczne | "Freeride eldorado" of Beskid Śląski: 720 m by chairlift, lines to Czyrna, Kopa Skrzyczeńska → Malinów, beech woods by Golgota and Juliany ([Tomasz Dębiec, powder.pl, 2013](https://www.skionline.pl/forum/topic/16763-%C5%9Bl%C4%85ski-potencja%C5%82/)). The author warned the open slopes were growing over | [Szczyrk Mountain Resort: touring only in set places and hours](https://zywiecinfo.pl/pl/13_sport/128099_skitury-w-beskidach-gdzie-mozna-jezdzic-legalnie-i-gdzie-trzeba-placic.html) | **added**, with Malinowska Skała and Czantoria |
| Czantoria | Steep, thin old beech forest, "nowhere better" when there is snow; bottom station below 400 m, so rarely | – | with Skrzyczne |
| Pilsko | The most named place outside the Tatras; northern slopes, lift | Resort bans touring on its pistes; the reserve got walking trails only on 24 Nov 2026 (same article; the order itself was not found) | yes, with a warning |
| Rysianka, Rycerzowa | Clearings and forest gaps around the huts | Rycerzowa reserve: skiing on marked trails only since 24 Nov 2026 | with Pilsko |
| Turbacz | Long, even and gentle; more tour than freeride ([drytooling.pl, 2013](https://drytooling.pl/baza/przewodnik-skiturowy/6238-skitury-turbacz-gorce)) | National park | **added** |
| Bieszczady: Rawki, Smerek, Wetlińska | Beech forest runs, best late February to early March ([Góry](https://www.goryonline.com/bieszczadzki-klasyk-skiturowy,2007559,i.html)) | Official corridors in the park | yes |
| Babia Góra | Diablak loop from Krowiarki | [Four park routes](https://bgpn.gov.pl/narciarstwo-i-skituring), at most 30 m off the line, until 31 March at the latest; reported closed on 15 Dec 2026 | no; worth adding when the park opens them |
| Karkonosze | Szrenica, Śnieżka | Off-trail skiing not allowed in the park, according to several blogs | no |
| Śnieżnik / Czarna Góra | Easy first tour, little said about powder | – | no |
| Jasná, Vrátna, Martinské hole | Slovak resorts with freeride zones (Jasná, Vrátna) | Paid touring at Jasná | with Chopok and Malá Fatra |

Many articles on "best freeride spots in Poland" are filler and were ignored. The Polski Klub SkiTurowy forum (skitury.fora.pl) has a conditions thread per region, but it blocks AI crawlers, so it was not used; worth reading yourself. The minimum bases for the new spots are guesses, like the other Beskidy ones.

## 5. Rules (primary sources read 2026-12-25)
- **TPN, [order 49/2026](https://tpn.gov.pl/pliki-do-pobrania/otworz/efe16ec6-b3ca-4f89-834d-adc8f0e6f6ef.pdf), in force since 7 Dec 2026:** touring on marked tourist trails and designated ski routes. Above treeline you may leave the line only as far as avalanche safety requires. Night closure 22:00–05:00 Dec–Feb, dusk to dawn from 1 March. Myślenickie Turnie–Kasprowy and Gąsienicowa–Liliowe are for going up only. Enough snow cover is required.
- **TANAP, [decree 26/2023](https://www.minv.sk/swift_data/source/verejna_sprava/vestnik_vlady_sr_rok_2022-2023/2023/vyhlaska_26.pdf):** 15 Dec–15 Apr, in the listed areas, entering only from the listed start points. Ski mountaineering also needs online registration, ID, a national mountaineering association card, and hours 05:00–19:00. Not checked for later amendments.
- **Bieszczady, [park page](https://bdpn.gov.pl/turystyka-narciarska):** descent corridors are for skiing down only, are not marked on the ground (download the GPX), must be finished by dusk, and need enough snow. Corridor names come from [8a.pl, 2024](https://8a.pl/8academy/?p=66926).

## 6. What counts as good: outside references
- [OpenSnow](https://support.opensnow.com/feature-guides/powder-quality): "Excellent" generally means 10+ inches (25 cm) overnight or that day. On Kasprowy that happens in some winters not at all, so the thresholds here are lower.
- [EAWS glossary](https://avalanches.org/glossary): critical new snow is 10–20 cm in unfavourable conditions (wind, cold, poor layering) and 20–30 cm in favourable ones. The alert range *is* the avalanche-critical range.

## 6a. What a good report needs (researched 2026-12-25)

| Finding | Source | What the bot does |
|---|---|---|
| Most important first: danger level, then places, problems, snowpack and weather | [EAWS information pyramid](https://www.avalanches.org/standards/information-pyramid/) | Tomorrow's verdict first, details further down; versions B and D |
| People keep the danger level (90 % right) but not the problems (44 %) or the critical slopes (24 %) | [ISSW 2023 study](https://arc.lib.montana.edu/snow-science/objects/ISSW2023_P2.56.pdf) | Level in every version; the slopes as a drawing in D |
| Icons without words are read poorly; with words everybody gets them | [Redesigning a bulletin, 2020](https://link.springer.com/chapter/10.1007/978-3-030-60114-0_26) | Every sign in D has its word next to it |
| Users preferred text and symbols to pictures (Norway, 222 people) | [Communicating avalanche warnings, 2018](https://www.researchgate.net/publication/325998928_Communicating_public_avalanche_warnings_-_what_works) | B and C stay plain text |
| A perfect powder day: 20–25 cm, soft layer below, storm starts warm and ends cold, little wind, a weekday | [wePowder, 2017](https://wepowder.com/en/weblog/2017/11/22/these-five-things-result-in-a-perfect-powderalert) | Snow, wind, and the crust warning. "Starts warm, ends cold" is not used yet |

These are summaries from web searches; the papers themselves were not read in full.

**New sources, checked live:**
- **TPN notice:** used for a day, then removed at the user's request.
- **SHMÚ snow depth** at Lomnický štít (11930), Skalnaté pleso (11931) and Štrbské pleso (11933). Identified by air pressure, which fits each height. Chopok has no snow sensor in the data.
- **IMGW hourly wind and temperature, seven days back:** three hours above 0.5 °C in a day count as a thaw, a daily mean above 45 km/h as a gale. These limits are guesses.
- **Meteoblue charts:** the website has a bot check and is not scraped. The all-in-one chart comes from the official image API, 16,000 credits.
- **TOPR cameras** (pogoda.topr.pl): linked, pictures not copied.

## 7. Open technical risks
- IMGW hydro-back and TOPR JSON are undocumented → message the user when a fetch fails.
- GitHub cron can start late, runs in UTC (summer time shifts it), and is disabled in public repos after 60 days without activity.
- The EAWS aggregator can lag a day → use TOPR and laviny.sk directly.
- IMGW's live feed puts codes (906, 998) into the snow depth field; the bot ignores values of 900 and up.
- Spring corn snow is not covered by this rule.
