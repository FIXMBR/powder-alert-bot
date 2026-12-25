"""All words the user sees, in every language. Add a language by adding a dictionary with the same keys."""

LANGUAGES = {
    "en": {
        "days": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
        "months": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
        "calm": "light wind", "some wind": "some wind", "windy": "strong wind", "stormy": "gale", "unknown wind": "wind ?",
        "sunny": "sunny", "partly cloudy": "mixed", "cloudy": "cloudy", "snowfall": "snowing", "rain": "rain",
        "powder": "POWDER", "big": "BIG POWDER", "epic": "EPIC POWDER", "jackpot": "POWDER WITHOUT WIND", "wait": "WAIT",
        "avalanche": "Avalanche", "today": "today", "for_tomorrow": "tomorrow", "fell": "{cm} fell", "to_come": "{cm} to come", "thaw": "but thaw", "wet": "thaw",
        "base": "Base", "new": "new since yesterday", "base_new": "Base + new since yesterday", "no_base": "base ?", "thin": "* thin or unknown base", "weak": "thin or unknown base", "no_bulletin": "no bulletin: {places}",
        "area_pl": "Tatras PL", "area_skw": "High Tatras SK", "area_skz": "West Tatras SK", "area_nt": "Low Tatras", "area_mf": "Malá Fatra",
        "area_vf": "Veľká Fatra", "area_bi": "Bieszczady", "area_bg": "Babia Góra",
        "crust": "Crust after a thaw ({days})", "gale": "Old snow hit by wind ({days})", "halny": "Halny: {days}",
        "later": "Later", "chance": "{chance}% for {cm}+ cm",
        "nothing": "No powder", "best": "Best: {places}.", "broken": "No data: {what}",
        "storm": "{cm} cm in 3 days, {days}", "storm_chance": "{chance}% for {cm}+ cm",
        "map_home": "Fresh snow by {day}, 48 h", "map_wide": "Fresh snow in 3 days, by {day}",
        "map_bieszczady": "Bieszczady", "map_fagaras": "Făgăraș",
        "map_credit": "Open-Meteo · AWS Terrain Tiles · © EuroGeographics",
        "trip_in": "in {days} days", "trip_now": "now", "trip_powder": "Morning with 14+ cm: {chance}%", "trip_best": "powder and sun: {day}, {chance}%",
        "trip_trend": "only a trend this early", "trip_far": "forecast from {day}", "sun": "sun",
        "trip_added": "Saved: {trip}", "trip_removed": "Removed: {trip}", "trip_none": "No such trip.",
        "trip_bad_dates": "I can't read these dates.", "trip_no_place": "I don't know this place.",
        "trip_help": "/wyjazd chopok 06.01-10.01\n/wyjazd zermatt 2800m 01.02-05.02",
        "unknown": "I don't know this command. /help shows everything.", "menu_help": "What this bot does and how to use it",
        "help": """<b>Powder bot from Kraków</b>
From November to mid-May, every morning at 8:37, it checks where there will be powder: Tatras, Beskidy, Fatras, Low Tatras, Bieszczady. It writes about the Alps and Făgăraș when {trip}+ cm in 3 days is on its way.

<b>What you get</b>
• The daily report: a poster and the meteoblue chart for Kasprowy
• An alert when there will be {loud}+ cm of fresh snow by tomorrow morning
• Forecasts for the trips you save here

<b>Trips</b>
<code>/wyjazd chopok 06.01-10.01</code>
day by day, with 3 days before. Any place works, best with a height: <code>/wyjazd zermatt 2800m 01.02-05.02</code>
<code>/urlop 06.02-10.02</code>
where to go then, out of {places} places
/wyjazdy: saved trips, <code>/usun chopok</code> removes it

<b>Other commands</b>
/raport: the report now
<code>/ocena 8 kasprowy</code>: how it really was, 1 to 10. We will use it to improve the bot after the winter
/ustawienia: what is set in this chat
/codziennie: daily report on or off
/alerty: alerts on or off
/motyw: dark or light pictures
/wersja: look of the report

Every chat has its own settings and trips.

<b>Alerts</b>
🚨 {loud}+ cm
🚨🔥🚨 {big}+ cm
🚨💎🚨 {loud}+ cm without wind
🚨🤯🚨 {epic}+ cm with moderate wind at most
⛔ a lot of snow, but avalanche level {wait} or 5

<b>How to read the pictures</b>
• Number on the map: fresh snow in the 48 h to tomorrow morning, in cm
• Amber ring: the base is thin or nobody measures it
• Powder %: chance of {powder}+ cm in 48 h
• Line and band: the middle forecast scenario, and where 60% of them are
• Came true: how often {powder}+ cm fell when it was forecast. {near}% at 1–2 days ahead, {far}% at 5–7

Avalanche levels: <a href="https://lawiny.topr.pl/">TOPR</a>, <a href="https://www.laviny.sk/">laviny.sk</a>, <a href="https://lawiny.gopr.pl/">GOPR</a>. Code: <a href="https://github.com/FIXMBR/powder-alert-bot">GitHub</a>""",
        "on": "on", "off": "off", "set_daily": "Daily report: {state}", "set_alerts": "Alerts: {state}", "set_style": "Look: {letter}, {style}", "set_theme": "Theme: {theme}", "theme_dark": "dark", "theme_light": "light",
        "set_trips": "Trips: {trips}", "set_none": "none", "set_change": "Change: /codziennie, /alerty, /wersja, /motyw, /wyjazd, /urlop, /usun",
        "members_only": "This bot is for members of our group. Send /start there first, then come back here.",
        "report_wait": "One moment.", "failed": "Powder bot failed",
        "style_help": "a: tables\nb: short\nc: sentences\nd: poster\nNow {now}. Change with /wersja d", "style_set": "Set: {style}",
        "style_full": "tables", "style_short": "short", "style_story": "sentences", "style_card": "poster",
        "menu_raport": "Report now", "menu_codziennie": "Daily report on or off", "menu_alerty": "Alerts on or off", "menu_motyw": "Pictures dark or light", "menu_ustawienia": "What is set in this chat", "menu_wersja": "Look: a, b, c or d", "menu_wyjazd": "Add: /wyjazd chopok 06.01-10.01",
        "menu_wyjazdy": "Trips saved here", "menu_usun": "Remove: /usun chopok",
        "group_joined": "I was added to {name} and will post there. /codziennie in the group turns the daily report off.",
        "group_added": "Somebody added me to {name}. Send /start there if I should post.", "chat_failed": "{name} got no report: {problem}",
        "comma": ".", "temperature": "Temp.", "snow": "New snow", "wind": "Wind", "powder_row": "Powder", "snow_cm": "snow, cm", "powder_days": "powder {n} of {days} days", "drive": "{hours} h drive", "near": "Near", "far": "Farther", "holiday_poor": "Little powder", "holiday_part": "forecast ends {day}", "holiday_far": "comparison from {day}", "holiday_what": "% = chance of {cm}+ cm in 48 h, without a gale or thaw", "hits": "Came true", "hits_what": "Came true = how often 10+ cm fell when it was forecast this early (Kasprowy, 3 winters)", "rate_help": "/ocena 8 kasprowy\n/ocena 3 chopok 26.12 wind crust", "rate_saved": "Saved: {place}, {day}, {score}/10", "menu_ocena": "How was it: /ocena 8 kasprowy", "backup_failed": "Backup of the records failed: {problem}", "holiday_help": "/urlop 06.02-10.02", "menu_urlop": "Where to go: /urlop 06.02-10.02",
        "level_1": "low", "level_2": "moderate", "level_3": "considerable", "level_4": "high", "level_5": "very high",
    },
    "pl": {
        "days": ("pon", "wt", "śr", "czw", "pt", "sob", "ndz"),
        "months": ("sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"),
        "calm": "słaby wiatr", "some wind": "umiarkowany wiatr", "windy": "silny wiatr", "stormy": "wichura", "unknown wind": "wiatr ?",
        "sunny": "słonecznie", "partly cloudy": "zmiennie", "cloudy": "pochmurno", "snowfall": "śnieg", "rain": "deszcz",
        "powder": "JEST PUCH", "big": "GRUBO SYPNĘŁO", "epic": "EPICKI PUCH", "jackpot": "PUCH BEZ WIATRU", "wait": "CZEKAJ",
        "avalanche": "Lawiny", "today": "dziś", "for_tomorrow": "jutro", "fell": "spadło {cm}", "to_come": "spadnie {cm}", "thaw": "ale odwilż", "wet": "odwilż",
        "base": "Podkład", "new": "świeży od wczoraj", "base_new": "Podkład + świeży od wczoraj", "no_base": "podkład ?", "thin": "* podkład słaby lub nieznany", "weak": "podkład słaby lub nieznany", "no_bulletin": "brak komunikatu: {places}",
        "area_pl": "Tatry PL", "area_skw": "Tatry Wysokie SK", "area_skz": "Tatry Zachodnie SK", "area_nt": "Niżne Tatry", "area_mf": "Mała Fatra",
        "area_vf": "Wielka Fatra", "area_bi": "Bieszczady", "area_bg": "Babia Góra",
        "crust": "Skorupa po odwilży ({days})", "gale": "Stary śnieg zwiany ({days})", "halny": "Halny: {days}",
        "later": "Dalej", "chance": "{chance}% na {cm}+ cm",
        "nothing": "Bez puchu", "best": "Najlepiej: {places}.", "broken": "Brak danych: {what}",
        "storm": "{cm} cm w 3 dni, {days}", "storm_chance": "{chance}% na {cm}+ cm",
        "map_home": "Świeży śnieg do {day}, 48 h", "map_wide": "Świeży śnieg w 3 dni, do {day}",
        "map_bieszczady": "Bieszczady", "map_fagaras": "Fogarasze",
        "map_credit": "Open-Meteo · AWS Terrain Tiles · © EuroGeographics",
        "trip_in": "za {days} dni", "trip_now": "trwa", "trip_powder": "Poranek z 14+ cm: {chance}%", "trip_best": "puch i słońce: {day}, {chance}%",
        "trip_trend": "na razie tylko trend", "trip_far": "prognoza od {day}", "sun": "słońce",
        "trip_added": "Zapisane: {trip}", "trip_removed": "Usunięte: {trip}", "trip_none": "Nie ma takiego wyjazdu.",
        "trip_bad_dates": "Nie rozumiem tych dat.", "trip_no_place": "Nie znam tego miejsca.",
        "trip_help": "/wyjazd chopok 06.01-10.01\n/wyjazd zermatt 2800m 01.02-05.02",
        "unknown": "Nie znam tej komendy. Wszystko jest w /help.", "menu_help": "Co robi ten bot i jak go używać",
        "help": """<b>Bot puchowy z Krakowa</b>
Od listopada do połowy maja codziennie o 8:37 sprawdza, gdzie będzie puch: Tatry, Beskidy, Fatry, Niżne Tatry, Bieszczady. O Alpach i Fogaraszach pisze, gdy idzie tam {trip}+ cm w 3 dni.

<b>Co dostajesz</b>
• Codzienny raport: plakat i wykres meteoblue dla Kasprowego
• Alert, gdy do jutra rana będzie {loud}+ cm świeżego śniegu
• Prognozę na wyjazdy, które tu zapiszesz

<b>Wyjazdy</b>
<code>/wyjazd chopok 06.01-10.01</code>
dzień po dniu, razem z 3 dniami przed. Działa każde miejsce, najlepiej z wysokością: <code>/wyjazd zermatt 2800m 01.02-05.02</code>
<code>/urlop 06.02-10.02</code>
gdzie wtedy najlepiej jechać, z {places} miejsc
/wyjazdy: zapisane wyjazdy, <code>/usun chopok</code> usuwa

<b>Pozostałe komendy</b>
/raport: raport teraz
<code>/ocena 8 kasprowy</code>: jak było naprawdę, od 1 do 10. Po zimie poprawimy na tym bota
/ustawienia: co jest ustawione w tym czacie
/codziennie: codzienny raport wł. lub wył.
/alerty: alerty wł. lub wył.
/motyw: obrazki ciemne lub jasne
/wersja: wygląd raportu

Każdy czat ma własne ustawienia i wyjazdy.

<b>Alerty</b>
🚨 {loud}+ cm
🚨🔥🚨 {big}+ cm
🚨💎🚨 {loud}+ cm bez wiatru
🚨🤯🚨 {epic}+ cm i najwyżej umiarkowany wiatr
⛔ dużo śniegu, ale lawinowa {wait} lub 5

<b>Jak czytać obrazki</b>
• Liczba na mapie: świeży śnieg z 48 h do jutra rana, w cm
• Pomarańczowa obwódka: podkład jest słaby albo nikt go nie mierzy
• Puch %: szansa na {powder}+ cm w 48 h
• Linia i pasmo: środkowy scenariusz prognozy i zakres, w którym mieści się 60% z nich
• Trafność: jak często zapowiadane {powder}+ cm naprawdę spadło. {near}% na 1–2 dni przed, {far}% na 5–7

Stopnie lawinowe: <a href="https://lawiny.topr.pl/">TOPR</a>, <a href="https://www.laviny.sk/">laviny.sk</a>, <a href="https://lawiny.gopr.pl/">GOPR</a>. Kod: <a href="https://github.com/FIXMBR/powder-alert-bot">GitHub</a>""",
        "on": "wł.", "off": "wył.", "set_daily": "Codzienny raport: {state}", "set_alerts": "Alerty: {state}", "set_style": "Wygląd: {letter}, {style}", "set_theme": "Motyw: {theme}", "theme_dark": "ciemny", "theme_light": "jasny",
        "set_trips": "Wyjazdy: {trips}", "set_none": "brak", "set_change": "Zmiana: /codziennie, /alerty, /wersja, /motyw, /wyjazd, /urlop, /usun",
        "members_only": "Ten bot jest dla członków naszej grupy. Napisz tam najpierw /start, potem wróć tutaj.",
        "report_wait": "Chwila.", "failed": "Bot puchowy nie zadziałał",
        "style_help": "a: tabele\nb: krótka\nc: zdaniami\nd: plakat\nTeraz {now}. Zmiana: /wersja d", "style_set": "Ustawione: {style}",
        "style_full": "tabele", "style_short": "krótka", "style_story": "zdaniami", "style_card": "plakat",
        "menu_raport": "Raport teraz", "menu_codziennie": "Codzienny raport: włącz lub wyłącz", "menu_alerty": "Alerty: włącz lub wyłącz", "menu_motyw": "Obrazki: ciemne lub jasne", "menu_ustawienia": "Co jest ustawione w tym czacie", "menu_wersja": "Wygląd: a, b, c albo d", "menu_wyjazd": "Dodaj: /wyjazd chopok 06.01-10.01",
        "menu_wyjazdy": "Wyjazdy zapisane tutaj", "menu_usun": "Usuń: /usun chopok",
        "group_joined": "Dodano mnie do {name}, będę tam pisać. /codziennie w grupie wyłącza codzienny raport.",
        "group_added": "Ktoś dodał mnie do {name}. Wyślij tam /start, jeśli mam pisać.", "chat_failed": "{name}: raport nie dotarł, {problem}",
        "comma": ",", "temperature": "Temp.", "snow": "Śnieg", "wind": "Wiatr", "powder_row": "Puch", "snow_cm": "śnieg, cm", "powder_days": "puch {n} z {days} dni", "drive": "{hours} h jazdy", "near": "Bliżej", "far": "Dalej", "holiday_poor": "Raczej bez puchu", "holiday_part": "prognoza sięga do {day}", "holiday_far": "porównanie od {day}", "holiday_what": "% = szansa na {cm}+ cm w 48 h, bez wichury i odwilży", "hits": "Trafność", "hits_what": "Trafność = jak często zapowiadane 10+ cm naprawdę spadło (Kasprowy, 3 zimy)", "rate_help": "/ocena 8 kasprowy\n/ocena 3 chopok 26.12 lodoszreń", "rate_saved": "Zapisane: {place}, {day}, {score}/10", "menu_ocena": "Jak było: /ocena 8 kasprowy", "backup_failed": "Kopia zapisów nie wyszła: {problem}", "holiday_help": "/urlop 06.02-10.02", "menu_urlop": "Gdzie jechać: /urlop 06.02-10.02",
        "level_1": "niski", "level_2": "umiarkowany", "level_3": "znaczny", "level_4": "wysoki", "level_5": "bardzo wysoki",
        # avalanche problems, as the bulletins name them
        "new snow": "świeży śnieg", "wind slab": "deski śnieżne", "persistent weak layers": "słabe warstwy",
        "wet snow": "mokry śnieg", "gliding snow": "zsuwy", "cornices": "nawisy",
        "no distinct avalanche problem": "brak wyraźnego problemu", "favourable situation": "sytuacja korzystna",
    },
}
_words = LANGUAGES["en"]


def language():
    return next(code for code, words in LANGUAGES.items() if words is _words)


def use(code):
    global _words
    if code not in LANGUAGES:
        raise ValueError(f"unknown language {code!r}; choose from {', '.join(LANGUAGES)}")
    _words = LANGUAGES[code]


def say(key, **values):
    text = _words.get(key, key)
    return text.format(**values) if values else text


def local(item, field="name"):
    """A field of a spot in the current language: 'name_pl' if it is there, otherwise 'name'."""
    return item.get(f"{field}_{language()}", item.get(field))


def weekday(day):
    return _words["days"][day.weekday()]


def day_name(day):
    return f"{weekday(day)} {day.day} {_words['months'][day.month - 1]}"


def day_range(first, last):
    """'1–2 sty', or 'pt 1 sty' for a single day."""
    if first == last:
        return day_name(first)
    months = _words["months"]
    if first.month == last.month:
        return f"{first.day}–{last.day} {months[last.month - 1]}"
    return f"{first.day} {months[first.month - 1]} – {last.day} {months[last.month - 1]}"
