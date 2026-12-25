# Powder alert

Every morning: a Telegram digest and a snow map of tomorrow's ski touring around Kraków, a separate loud alert when
it is really good, and a trip message when a big storm is heading for the Alps or Făgăraș.

**Made for Kraków.** The places, the snow stations and the maps are chosen for day trips from there: the Tatras, Beskidy,
Fatras, Low Tatras and Bieszczady. For another city, change `spots.json` and make new maps with `scripts/make_basemap.py`.

It reports snow, not safety. Read the avalanche bulletin yourself before you go.

## Set up (about 10 minutes)
1. In Telegram, write to **@BotFather**, send `/newbot`, and copy the token into `.env`:
   `TELEGRAM_BOT_TOKEN=...`
2. Write anything to your new bot, then run `python3 -m powder --chat-id` and add the number to `.env`:
   `TELEGRAM_CHAT_ID=...`
3. `pip install -r requirements.txt` (Pillow and numpy, for the pictures), then run `python3 -m powder`. The digest should arrive in Telegram.

`.env`, `chats.json` and `data/` hold keys and chats. They stay on your computer; `scripts/pre-commit` refuses to commit them.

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

## Commands
| | |
|---|---|
| `python3 -m powder --dry-run --no-meteoblue` | print the messages; sends nothing, costs nothing |
| `python3 -m powder.compare` | which forecast has been best on Kasprowy so far |
| `python3 -m unittest` | tests |

## The report right now
`/raport` in Telegram. It comes to the chat that asked. The meteoblue chart comes with it: it is bought once a day, by whichever report comes first, and then used again. The commands are in the chat's menu
(`python3 -m powder --set-menu` puts them there).

## Four looks of the report
`/wersja d` (or a, b, c) in Telegram. It applies to the chat it is written in, from the next report on.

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
From 18 days ahead you get a picture with the days of the trip and three days before it, every third day at first and every morning in the last week.
It is built from 82 forecast scenarios (31 for the last days): the line is the middle one, the band holds 60 % of them. From 6 days before the start the
meteoblue chart of that place comes too. Trips belong to the chat they were written in.

## Where to go
`/urlop 06.02-10.02` compares 23 places from the Beskidy to Chamonix for these days and names the best one, plus the best one of the other kind (near or far).
It counts powder days in 51 scenarios: 10 cm or more in 48 h, no gale, no thaw. A far place wins only when it promises 0.7 powder days more.
Places with a thin or unknown base today are not recommended, nor those at avalanche level 4 when you leave within 3 days. It reaches 14 days ahead; dates further
away are saved and the comparison comes by itself. One holiday per chat; `/usun urlop` removes it. The places are in `spots.json` (`hours` = drive from Kraków, `vacation` = places used only here).

## What it remembers
To make the bot better after the winter, every run is kept in `data/`:

- `log.jsonl`: one line a day, the summary. `python3 -m powder.compare` reads it.
- `raw/`: everything the run saw and decided, about 0.3 MB: forecasts hour by hour for all places, 51 scenarios, every snow station, avalanche bulletins, verdicts, alerts and the version of the code.
- `ratings.jsonl`: `/ocena 8 kasprowy` or `/ocena 3 chopok 26.12 wind crust`, 1 to 10. Without a name, only whether it came from a private chat or a group.

`data/` is a git repository of its own. When it has a remote, the morning run sends the new records there. Use a **private** one. No chats, people or trips are in it.

## Who gets what
Every chat, a person or a group, has its own trips, its own look, its own daily report and alerts. Nothing set in one shows in another.

| | |
|---|---|
| `/help` | what the bot does, all commands, how to read the pictures |
| `/raport` | the full report now, in the chat that asked |
| `/ustawienia` | everything that is set in this chat |
| `/codziennie` | daily report on or off |
| `/alerty` | powder alerts and big Alps storms on or off |
| `/wyjazd`, `/wyjazdy`, `/usun` | trips of this chat. Their reports come until the trip is over or removed |
| `/wersja` | look of the report in this chat |
| `/motyw` | dark or light pictures in this chat |

- **Groups:** add the bot to a group yourself and it posts there. If somebody else added it, send `/start` in that group.
- **People:** members of those groups can write to the bot in private. Their daily report starts switched off, as the group has it. Everybody else is turned away.
- In a group, anybody can use the commands.

All of it is kept in `chats.json`, which never goes into git. `.env` needs only your own `TELEGRAM_CHAT_ID`.

## Git
`cp scripts/pre-commit .git/hooks/ && chmod +x .git/hooks/pre-commit` makes git refuse a commit with a key, a token or a chat id in it.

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
