# Powder alert

Every morning: a Telegram digest and a snow map of tomorrow's ski touring around Kraków, a separate loud alert when
it is really good, and a trip message when a big storm is heading for the Alps or Făgăraș.

It reports snow, not safety. Read the avalanche bulletin yourself before you go.

## Set up (about 10 minutes)
1. In Telegram, write to **@BotFather**, send `/newbot`, and copy the token into `.env`:
   `TELEGRAM_BOT_TOKEN=...`
2. Write anything to your new bot, then run `python3 -m powder --chat-id` and add the number to `.env`:
   `TELEGRAM_CHAT_ID=...`
3. `pip install -r requirements.txt` (Pillow and numpy, for the pictures), then run `python3 -m powder`. The digest should arrive in Telegram.
4. Put this folder in a **private** GitHub repository. `.env` stays on your computer.
5. In the repository: Settings → Secrets and variables → Actions. Add `TELEGRAM_BOT_TOKEN`,
   `TELEGRAM_CHAT_ID` and `METEOBLUE_API_KEY`.
6. Actions → *powder digest* → *Run workflow* to try it there.

## Running by itself on this computer
`systemd/install.sh` sets up two timers for your user:

- `stefan-snieg`: the full report at 8:37, November to mid-May. If the computer was off, it goes out when it is on again. After a failure it tries again every 10 minutes, a few times.
- `stefan-snieg-inbox`: waits for messages such as `/raport` and `/wyjazd`.

| | |
|---|---|
| `systemctl --user list-timers 'stefan-snieg*'` | when it runs next |
| `systemctl --user start stefan-snieg` | send the report now (also to the group) |
| `journalctl --user -u stefan-snieg -n 50` | what went wrong |
| `systemctl --user disable --now stefan-snieg.timer stefan-snieg-inbox.timer` | switch it off |

GitHub (steps 4 to 6 above) is the alternative. Do not use both, or everything arrives twice.

## Commands
| | |
|---|---|
| `python3 -m powder --dry-run --no-meteoblue` | print the messages; sends nothing, costs nothing |
| `python3 -m powder.compare` | which forecast has been best on Kasprowy so far |
| `python3 -m unittest` | tests |

## The report right now
`/raport` in your private chat with the bot. Only you get it. The meteoblue chart comes with it: it is bought once a day, by whichever report comes first, and then used again. The commands are in the chat's menu
(`python3 -m powder --set-menu` puts them there).

## Four looks of the report
`/wersja d` (or a, b, c) in Telegram. It applies to you and the group, from the next report on.

| | |
|---|---|
| a | map with tables under it |
| b | map with a few lines |
| c | map with a few sentences |
| d | one poster with everything (default choice since 25 Dec 2026) |

A morning is one message, plus the meteoblue chart without a sound. More comes only when there is a reason: the loud alert, a new
storm in the Alps (with their map when 20 cm or more is on its way). An amber ring on the map means a thin or unknown base.

`powder/draw.py` holds colours and drawing tools, `powder/map.py` the map, `powder/card.py` the poster, `powder/message.py` all
the words. Try changes with `python3 -m powder --dry-run --no-meteoblue`: it saves the pictures as `picture1.jpg` and so on.

## Your trips
Write to the bot in Telegram:

    /wyjazd chopok 06.01-10.01
    /wyjazd zermatt 2800m 01.02-05.02
    /wyjazdy
    /usun chopok

It answers within seconds. In the terminal:
`python3 -m powder --add-trip "chopok 06.01-10.01"`. Any place works; for a town, add the height you will ski at.
From 18 days ahead you get a report, every third day at first and every morning in the last week, built from 82 forecast scenarios (31 for the last days). Trips are in `trips.json`.

## Group chat (optional)
1. Add the bot to the group, then run `python3 -m powder --chat-id`. The group's number starts with a minus.
2. Put it in `.env` as `TELEGRAM_GROUP_ID=...`, and on GitHub as a secret.

The group gets the powder alerts, the map, the digest and the big Alps storms. Your trip reports and the answers to
commands go only to your private chat, and `/wyjazd` typed in the group is ignored. Leave `TELEGRAM_CHAT_ID` as your own.

## When does it alert?
- **Loud:** 🚨 14 cm or more by tomorrow morning, 🚨🔥 20 or more, with no thaw and enough base.
- **Two top alerts, worth the same:** 🚨💎 14 cm or more in the Tatras with hardly any wind (54 h mean of 20 km/h or less), and 🚨🤯 30 cm or more
  with at most moderate wind (30 km/h). Five days in three winters.
- From avalanche level 4 all of these turn into WAIT, whatever the base or the weather.
- The avalanche level is marked *dziś* or *jutro*: in the morning only today's bulletin exists.
- **Worth a look** (in the digest): 10 cm or more. **Heads-up:** 12 cm or more for the day after tomorrow.
- **Trip:** two forecast models give 40 cm or more in 72 h, up to 10 days ahead. One early hint, one more when it firms up.

- **On the horizon** (in the digest): 4 to 14 days ahead, the share of 51 ECMWF runs that give a big storm. Shown from 25%. Nobody has checked how good these odds are.

## Language
`"language"` in `spots.json` is `"pl"` or `"en"`. The words are in `powder/texts.py`. A spot can have a `name_pl`.

The numbers are at the top of `powder/rules.py`, the spots in `spots.json`. The reasons are in `RESEARCH.md`, the wish list is in `TODO.md`.
The rule has been checked on Kasprowy only.
`scripts/make_basemap.py` rebuilds the terrain in `assets/`; it is needed only if the map area in `powder/map.py` changes.

## meteoblue credits
A normal day costs 24,000: 8,000 for the Kasprowy forecast, which only feeds `powder.compare`, and 16,000 for the chart.
The bot stops at 60,000 a day and 9 million in total. `--dry-run` without `--no-meteoblue` spends 8,000 that are not in the log.
