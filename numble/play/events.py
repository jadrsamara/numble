"""
Seasons and holidays: when each runs (worked out from the calendar, no input needed), its challenge,
and the badge + avatar item it gives. They can only be earned while the event runs and are kept forever.

Days are UTC. Ramadan and the Eids follow the Umm al-Qura calendar (moon sighting can move them a day).
Seasons run for their first two weeks (winter comes early, right before the Christmas countdown). The biggest holidays (MAJOR) also get a 2-week countdown and an extra
week after; their challenge counts only during the holiday itself. Western and Orthodox Easter both count, and
Christmas runs from Western Christmas Eve to Orthodox Christmas (Jan 7).
"""
import datetime
import functools
import logging

from convertdate import hebrew
from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from hijridate import Gregorian, Hijri
from lunardate import LunarDate

from .avatar_parts import item_svg
from .models import Achievement, Game, counted_games, friend_ids

DAY = datetime.timedelta(days=1)
LEAD, TAIL = 14, 7
MAJOR = {"christmas", "eidfitr", "eidadha"}  # these get the countdown and the week after
ALL_MODES = ["easy", "medium", "hard", "blind", "2d"]

# key: (name, emoji, colour, goal (kind, need, words), item (label, avatar slot, part key), badge name)
EVENTS = {
    "winter": ("Winter", "❄️", "#3b8fd9", ("wins", 10, "Win 10 games"), ("Knitted beanie", "hat", "ev_beanie"), "Frostbite"),
    "spring": ("Spring", "🌸", "#e0679a", ("wins", 10, "Win 10 games"), ("Blossom crown", "hat", "ev_blossom"), "In Bloom"),
    "summer": ("Summer", "☀️", "#f0a20f", ("wins", 10, "Win 10 games"), ("Straw sun hat", "hat", "ev_sunhat"), "Sunkissed"),
    "autumn": ("Autumn", "🍂", "#c8641e", ("wins", 10, "Win 10 games"), ("Plaid scarf", "neck", "ev_scarf"), "Leaf Peeper"),
    "newyear": ("New Year", "🥂", "#c9a227", ("win_days", 3, "Win on 3 different days"), ("Champagne toast", "pet", "ev_toast"), "Fresh Start"),
    "lunar": ("Lunar New Year", "🧧", "#c0392b", ("wins", 8, "Win 8 games (8 is lucky)"), ("Lucky red knot", "neck", "ev_knot"), "Lucky Eight"),
    "valentine": ("Valentine's", "💘", "#e63970", ("friend_day", 1, "Win on the same day as a friend"), ("Heart balloon", "pet", "ev_balloon"), "Better Together"),
    "ramadan": ("Ramadan", "🌙", "#d4a72c", ("daily_days", 10, "Win the daily on 10 days"), ("Lantern night", "background", "ev_lanterns"), "Ramadan Nights"),
    "eidfitr": ("Eid al-Fitr", "🎉", "#1f9d6b", ("wins", 3, "Win 3 games during Eid"), ("Gold star pin", "neck", "ev_star"), "Eid Mubarak"),
    "pi": ("Pi Day", "🥧", "#6b4fd8", ("tries_max", 1, "Win in 3 tries or fewer"), ("Pi pin", "neck", "ev_pi"), "Irrational"),
    "fools": ("April Fools", "🃏", "#2f80c4", ("modes", ["blind"], "Win a Blind game"), ("Jester hat", "hat", "ev_jester"), "Fooled You"),
    "easter": ("Easter", "🐣", "#8e7cc3", ("win_days", 4, "Win on 4 Easter days"), ("Painted egg", "pet", "ev_egg"), "Egg Hunter"),
    "earth": ("Earth Day", "🌍", "#2e8b57", ("wins", 1, "Win any game"), ("Leaf canopy", "background", "ev_leaves"), "Green Thumb"),
    "eidadha": ("Eid al-Adha", "🐑", "#b8860b", ("wins", 4, "Win 4 games during Eid"), ("Little lamb", "pet", "ev_lamb"), "Eid al-Adha"),
    "halloween": ("Halloween", "🎃", "#ff7518", ("modes", ["blind", "hard"], "Win a Blind and a Hard game"), ("Witch hat", "hat", "ev_witch"), "Spooky"),
    "hanukkah": ("Hanukkah", "🕯️", "#1f5fbf", ("win_days", 8, "Win on all 8 days"), ("Lit candle", "pet", "ev_candle"), "Eight Nights"),
    "christmas": ("Christmas", "🎄", "#2f8f4e", ("wins", 5, "Win 5 games"), ("Santa hat", "hat", "ev_santa"), "Ho Ho Ho"),
    "birthday": ("Numble's birthday", "🎂", "#3a9bdc", ("modes", ALL_MODES, "Win every mode once"), ("Birthday-cake hat", "hat", "ev_cake"), "Party Guest"),
    "fibonacci": ("Fibonacci Day", "🌀", "#55acee", ("tries_exact", 1, "Win in exactly 3 tries"), ("Glowing digits", "background", "ev_digits"), "Golden Ratio"),
}
# holidays show first when one runs during a season
SEASONS = {"winter", "spring", "summer", "autumn"}

logger = logging.getLogger("django")
_first_day = None


def today():
    return datetime.datetime.now(datetime.timezone.utc).date()


def easter(year, orthodox=False):
    """Easter Sunday: the anonymous Gregorian algorithm, or Meeus' Julian one moved to the Gregorian calendar (1900-2099)."""
    if orthodox:
        a, b, c = year % 4, year % 7, year % 19
        d = (19 * c + 15) % 30
        month, day = divmod(d + (2 * a + 4 * b - d + 34) % 7 + 114, 31)
        return datetime.date(year, month, day + 1) + 13 * DAY
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return datetime.date(year, month, day + 1)


def hijri(year, month, day):
    return datetime.date(*Hijri(year, month, day).to_gregorian().datetuple())


def first_day():
    """The day of the very first game: Numble's birthday."""
    global _first_day
    if _first_day is None:
        _first_day = Game.objects.order_by("pk").values_list("date", flat=True).first()
    return _first_day


@functools.lru_cache
def periods(year):
    """(key, first day, last day) of every event starting around `year`."""
    d = datetime.date

    def days(start, n):
        return start, start + (n - 1) * DAY

    out = [("winter", *days(d(year, 11, 26), 14)), ("spring", *days(d(year, 3, 20), 14)),
           ("summer", *days(d(year, 6, 21), 14)), ("autumn", *days(d(year, 9, 22), 14)),
           ("newyear", d(year - 1, 12, 31), d(year, 1, 3)), ("lunar", *days(LunarDate(year, 1, 1).to_solar_date(), 7)),
           ("valentine", d(year, 2, 12), d(year, 2, 14)), ("pi", d(year, 3, 14), d(year, 3, 14)),
           ("fools", d(year, 4, 1), d(year, 4, 1)), ("earth", d(year, 4, 22), d(year, 4, 22)),
           ("halloween", d(year, 10, 29), d(year, 10, 31)), ("fibonacci", d(year, 11, 23), d(year, 11, 23)), ("christmas", d(year, 12, 24), d(year + 1, 1, 7)),
           ("hanukkah", *days(d(*hebrew.to_gregorian(year + 3761, 9, 25)), 8))]
    west, east = easter(year), easter(year, orthodox=True)  # Good Friday to Easter Monday; one span if a week or less apart
    out += [("easter", west - 2 * DAY, east + DAY)] if east - west <= 7 * DAY else [
        ("easter", west - 2 * DAY, west + DAY), ("easter", east - 2 * DAY, east + DAY)]
    for h in {Gregorian(year, 1, 1).to_hijri().year, Gregorian(year, 12, 31).to_hijri().year}:
        fitr = hijri(h, 10, 1)
        out += [("ramadan", hijri(h, 9, 1), fitr - DAY), ("eidfitr", *days(fitr, 3)), ("eidadha", *days(hijri(h, 12, 10), 4))]
    born = first_day()
    if born and (born.month, born.day) != (2, 29):
        out.append(("birthday", *days(born.replace(year=year), 7)))
    return out


def label_year(key, start, end):
    return str(end.year if key == "newyear" else start.year)


def current(day=None):
    """What runs on `day` (today): [{key, phase (before/during/after), start, end, year, spans}], the one to show first first:
    holidays always before seasons, then running before countdown before week-after, then the shorter one.
    `spans` are every stretch of the event that counts for its challenge this year (Easter has two)."""
    day = day or today()
    found = {}
    all_periods = [p for year in (day.year - 1, day.year, day.year + 1) for p in periods(year)]
    for key, start, end in all_periods:
        lead, tail = (LEAD, TAIL) if key in MAJOR else (0, 0)
        if not start - lead * DAY <= day <= end + tail * DAY:
            continue
        phase = "before" if day < start else "after" if day > end else "during"
        if key in found and found[key]["phase"] == "during":
            continue
        year = label_year(key, start, end)
        spans = sorted({(s, e) for k, s, e in all_periods if k == key and label_year(k, s, e) == year})
        found[key] = {"key": key, "phase": phase, "start": start, "end": end, "year": year, "spans": spans}
    rank = {"during": 0, "before": 1, "after": 2}
    return sorted(found.values(), key=lambda e: (e["key"] in SEASONS, rank[e["phase"]], e["end"] - e["start"]))


def progress(user, event):
    """(have, need) toward the event's challenge, from the player's wins while it ran."""
    kind, need, _ = EVENTS[event["key"]][3]
    during = Q()
    for start, end in event["spans"]:
        during |= Q(date__range=(start, end))
    wins = counted_games().filter(during, user=user, game_won=True, game_completed=True)
    if kind == "modes":
        return wins.filter(game_mode__in=need).values("game_mode").distinct().count(), len(need)
    if kind == "wins":
        have = wins.count()
    elif kind == "win_days":
        have = wins.values("date").distinct().count()
    elif kind == "daily_days":
        have = wins.filter(game_mode="daily").values("date").distinct().count()
    elif kind == "tries_max":
        have = int(wins.filter(number_of_tries__lte=3).exists())
    elif kind == "tries_exact":
        have = int(wins.filter(number_of_tries=3).exists())
    else:  # friend_day
        days = wins.values("date")
        have = int(counted_games().filter(user_id__in=friend_ids(user), game_won=True, date__in=days).exists())
    return min(have, need), need


def badge(code, tier):
    """An event badge as the badge templates want it; tier is the year (or "any" for an avatar item's lock)."""
    name, emoji, color, (_, _, words), _, title = EVENTS[code[3:]]
    when = name if tier == "any" else f"{name} {tier}"
    return {"code": code, "tier": tier, "name": title, "text": f"{words} during {when}", "event": True}


def award(user, game):
    """Event badges this win earned (each comes with its avatar item). Never lets a problem affect the game."""
    if not game.game_won:
        return []
    try:
        new = []
        with transaction.atomic():  # a database error here must not undo the game being saved around it
            for event in current():
                if event["phase"] != "during" or earned(user, event):
                    continue
                have, need = progress(user, event)
                if have >= need:
                    code = "ev_" + event["key"]
                    Achievement.objects.get_or_create(user=user, code=code, tier=event["year"], defaults={"game": game})
                    new.append(badge(code, event["year"]))
        return new
    except Exception:
        logger.exception("events: award failed")
        return []


def player(request):
    user = request.user
    return user if user.is_authenticated and user.username != "Anonymous" else None


def earned(user, event):
    return Achievement.objects.filter(user=user, code="ev_" + event["key"], tier=event["year"]).exists()


def state(request):
    """What the page needs to theme itself and show the event cards, ready for JSON; empty when themes are off.
    Progress is only looked up on Home and Play, the pages that show the cards."""
    if request.COOKIES.get("no_themes"):
        return []
    user = player(request)
    cards = getattr(request.resolver_match, "url_name", "") in ("index", "play_view") and not request.COOKIES.get("no_event_cards")
    out = []
    for event in current():
        name, emoji, _, (_, _, words), (item, slot, part), title = EVENTS[event["key"]]
        end = event["end"]
        row = {"key": event["key"], "phase": event["phase"], "name": name, "emoji": emoji, "goal": words, "item": item, "badge": title,
               "start": event["start"].isoformat(), "starts": f'{event["start"]:%b} {event["start"].day}', "ends": f"{end:%b} {end.day}",
               "left": (end + TAIL * DAY - today()).days, "cards": cards, "guest": not user, "signup": reverse("play:signup_view")}
        if cards:
            row["art"] = item_svg(slot, part, 40)
        if cards and user:
            row["have"], row["need"] = progress(user, event)
            row["earned"] = earned(user, event)
        out.append(row)
    return out


def won(request, game):
    """For the line under a win: each running event this game counted toward, with the progress it brought."""
    user = player(request)
    if not (user and game.game_won and game.user_id == user.pk) or request.COOKIES.get("no_themes") or request.COOKIES.get("no_event_cards"):
        return []
    if not counted_games().filter(pk=game.pk).exists():
        return []
    out = []
    for event in current():
        if event["phase"] == "during" and any(s <= game.date <= e for s, e in event["spans"]):
            name, emoji, _, _, (item, slot, part), title = EVENTS[event["key"]]
            have, need = progress(user, event)
            out.append({"emoji": emoji, "have": have, "need": need, "item": item, "art": item_svg(slot, part, 72), "badge": title, "earned": earned(user, event),
                        "percent": 100 * have // need})
    return out
