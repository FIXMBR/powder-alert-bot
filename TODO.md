# To do

Everything asked for, so nothing gets lost.

## Open
- [ ] Meteoblue against the others on Kasprowy: `python3 -m powder.compare` after 30+ days and a few storms. If it wins, put it into the alert rule.
- [ ] Find anyone who measures snow in the Fatras or on Pilsko (huts, resorts, HZS). Then check the borrowed bases.
- [ ] Chopok: ask SHMÚ whether its daily snow reading is available the same day.
- [ ] Check how good the two-week odds are. They are logged every day under `horizon`.
- [ ] Babia Góra: add it when the park opens its ski routes (reported closed on 15 Dec 2026).
- [ ] Pilsko: find the reserve order of 24 Nov 2026 itself. So far only a news article.
- [ ] Spring corn snow. Not covered at all.

- [x] Group chat "powder alert" connected.

- [ ] After the audit: which message lines to cut or move (numbers in `docs/index.html`).
- [ ] The forecast half sees only 9 of 24 days with 10+ cm coming. Try other models or lower limits.

- [ ] In spring: how good were the odds 8 to 14 days ahead? Compare `odds_10cm` in the log with the snow that fell.

- [ ] In spring: go through `data/raw` and the ratings, and correct the limits place by place.

## Ideas, waiting for a yes or no
- [ ] **"Kto jedzie?" poll** in the group after a loud alert.
- [ ] **What changed since yesterday:** "Kasprowy went from 8 to 15 cm".
- [ ] **Best hours:** when it stops snowing, clears up and the wind drops.
- [ ] **Storm starts warm, ends cold:** a known sign of good powder. Can be tested on the three winters.
- [ ] **Weekday or weekend, holidays:** how crowded it will be.

## Done
- [x] Research: sources, spots, rules, what counts as good powder
- [x] Backtest on three winters on Kasprowy
- [x] Meteoblue: first test on Kasprowy, saving credits
- [x] Telegram bot, daily digest, loud alerts
- [x] One Tatra alert with three areas instead of many
- [x] Map of where the powder falls
- [x] Excitement levels and the powder-without-wind jackpot
- [x] Wind in general
- [x] Polish, as an option, switched on
- [x] More places Polish freeriders talk about: Skrzyczne, Turbacz, and Rysianka and Rycerzowa with Pilsko
- [x] Two-week outlook
- [x] Clouds, sun and temperature
- [x] Clearer structure, fewer emoji, the siren stays
- [x] Trip reports: `/wyjazd chopok 06.01-10.01`
- [x] Group chat support that keeps my trips private
- [x] Runs by itself on this computer: `stefan-snieg`, 8:37 every morning
- [x] `/raport` for the digest at any time, and a command menu
- [x] Two separate maps, the nearby one larger, Bieszczady and Făgăraș as insets
- [x] Links to meteoblue for every place
- [x] Meteoblue chart for Kasprowy every day, through the official API
- [x] Four versions of the report: `/wersja a`, `b`, `c`, `d`
- [x] Crust warning, Slovak snow stations, camera link
- [x] The group gets the loud alert even if I had it already
- [x] New look: one poster with the map inside, cleaner maps, one message a morning
- [x] Shorter messages everywhere
- [x] IMGW has its morning reading by 8:37 (checked 25 Dec 2026)
- [x] Audit of all rules, 12 mistakes fixed, report with message templates in `docs/`
- [x] Rule tested on Chopok and Lysá hora, better stations for Tatry Wysokie, Turbacz, Bieszczady, Skrzyczne, Pilsko
- [x] Top alert: 14 cm without wind or 30 cm with moderate wind
- [x] No evening messages (decided 25 Dec 2026)
- [x] Avalanche level named per region, in the messages and on the poster
- [x] Meteoblue chart comes with `/raport` too, fetched once a day
- [x] No text under the poster and the chart
- [x] TPN notice removed again, you judge that yourself
- [x] Everything per person or group: trips, look, daily report on or off (`/codziennie`)
- [x] `/alerty` turns all alerts off or on, `/ustawienia` shows what is set in a chat
- [x] Local git repository, with a guard against committing secrets
- [x] Meteoblue chart with wind speed and gusts as curves
- [x] Old base and new snow shown apart, only where a station measures snow
- [x] Meteoblue chart in dark colours, made here (meteoblue has no dark version)
- [x] `/motyw`: dark or light pictures, per chat
- [x] Trips as a picture, day by day with three days before, and the meteoblue chart of the place in the last week
- [x] `/urlop 06.02-10.02`: which of 23 places is likely to be best
- [x] How often the forecast comes true, by days ahead, on the trip and `/urlop` pictures
- [x] Every run kept in full in `data/raw`, and `/ocena 8 kasprowy` to say how it really was
- [x] `/help`: what the bot does, all commands, how to read the pictures
- [x] On GitHub: FIXMBR/powder-alert-bot (public, so nothing personal in it)
- [x] This list
