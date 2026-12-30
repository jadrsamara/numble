"""The owner's stats page: who plays, whether they come back, and where visitors come from. The data is saved by tracking.py."""
import datetime
from collections import Counter
from functools import wraps
from pathlib import Path
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.models import User
from django.db.models import Count, Max, Min, Q, Sum
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache

from .models import ActivityDay, Game, SignupSource, TrafficCount, UserAction

TABS = {"overview": "Overview", "users": "Users", "traffic": "Traffic", "bots": "Potential bots"}
STATUSES = {"active": "Active", "joined": "Just joined", "quiet": "Quiet", "stopped": "Stopped"}
ONLINE = datetime.timedelta(minutes=5)
WEEK, MONTH, DAY = 7, 28, datetime.timedelta(days=1)
PAGE_SIZE = 10
ACTION_NAMES = {
    "game_started": "Started a game", "game_finished": "Finished a game", "game_won": "Won a game", "avatar_saved": "Saved their avatar",
    "look_saved": "Saved a look", "profile_edited": "Edited their profile", "followed": "Followed a player", "reacted": "Reacted in the feed",
    "challenge_shared": "Shared a challenge", "challenge_accepted": "Accepted a challenge",
}


# --- Access ---

def is_owner(request):
    try:
        return request.user.is_authenticated and request.user.is_active and request.user.pk in settings.OWNER_IDS
    except Exception:  # any doubt means no
        return False


def owner_only(view):
    @never_cache
    @wraps(view)
    def wrapper(request):
        if not is_owner(request):
            raise Http404
        return view(request)
    return wrapper


# --- People ---

class Person:
    """A member, or someone who played without an account."""

    def __init__(self, who, name, user=None):
        self.who, self.name, self.user = who, name, user
        self.joined = user.date_joined if user else None  # a guest joins on their first day
        self.origin = None  # their SignupSource
        self.active, self.seen = set(), set()  # days they played or changed something; days they had the site open
        self.actions, self.last = Counter(), {}  # per action: how many, and the last time
        self.last_seen = None

    def did(self, action, count, day, at):
        self.actions[action] += count
        self.last[action] = max(at, self.last.get(action, at))
        if action != "game_started":
            self.active.add(day)

    def finish(self, today):
        self.days = self.active | self.seen
        self.joined = self.joined or min(self.last.values())
        self.last_action = max(self.last.values(), default=None)
        self.played = "game_finished" in self.actions
        self.came_back = any(day > self.joined.date() for day in self.days)
        self.real = bool(self.days or self.actions)  # never seen in a real browser and never did a thing: potentially a bot
        idle = (today - max(self.active, default=datetime.date.min)).days
        new = (today - self.joined.date()).days < WEEK
        self.status = "active" if idle < WEEK else "joined" if new else "quiet" if idle < 30 else "stopped"
        self.status_name = STATUSES[self.status]
        return self

    def action_rows(self):
        return [(ACTION_NAMES.get(action, action), count, ago(self.last[action])) for action, count in self.actions.most_common()]


def everyone(today):
    people = {f"u{user.pk}": Person(f"u{user.pk}", user.username, user)
              for user in User.objects.exclude(username="Anonymous").select_related("avatar")}

    # members' games go back to the first day of the site
    games = Game.objects.filter(number_of_tries__gt=0).exclude(user__username="Anonymous").values("user_id", "date").annotate(
        started=Count("pk"), finished=Count("pk", filter=Q(game_completed=True)), won=Count("pk", filter=Q(game_won=True)),
        began=Max("start_time"), ended=Max("finish_time"))
    for day in games:
        at = datetime.datetime.combine(day["date"], max(day["began"], day["ended"] or day["began"]), datetime.timezone.utc)
        for action in ("started", "finished", "won"):
            if day[action]:
                people[f"u{day['user_id']}"].did(f"game_{action}", day[action], day["date"], at)

    for row in UserAction.objects.all():
        if row.who not in people and row.who[0] == "g":
            people[row.who] = Person(row.who, f"Guest {row.who[1:5]}")
        if row.who in people:
            people[row.who].did(row.action, row.count, row.day, row.last_at)

    guests = [who for who in people if who[0] == "g"]
    for row in ActivityDay.objects.filter(Q(who__startswith="u") | Q(who__in=guests)):
        if row.who in people:
            person = people[row.who]
            person.seen.add(row.day)
            person.last_seen = max(row.last_seen, person.last_seen or row.last_seen)
    for origin in SignupSource.objects.filter(Q(who__startswith="u") | Q(who__in=guests)):
        if origin.who in people:
            people[origin.who].origin = origin
    return [person.finish(today) for person in people.values()]


# --- Small pieces the page is made of ---

def ago(moment):
    if moment is None:
        return "never"
    minutes = int((timezone.now() - moment).total_seconds() // 60)
    if minutes < 1:
        return "just now"
    for size, name in ((60 * 24, "day"), (60, "hour"), (1, "min")):
        if minutes >= size:
            n = minutes // size
            return f"{n} {name}{'s' if n > 1 and name != 'min' else ''} ago" if n < 60 or name != "day" else f"{moment:%b} {moment.day}, {moment.year}"


def last_days(today, count):
    return [today - DAY * i for i in reversed(range(count))]


def bars(values):
    """A small bar per day, from {day: number}; None means we weren't counting yet."""
    top = max([n for n in values.values() if n] or [1])
    return [{"n": n, "tip": f"{day:%b} {day.day}: {'not known' if n is None else n}", "height": max(round(100 * n / top), 3) if n else 0}
            for day, n in values.items()]


def ranking(counter):
    top = max(counter.values(), default=1)
    return [{"name": name or "not known", "n": n, "width": round(100 * n / top, 1)} for name, n in counter.most_common() if n > 0]


def choice(request, name, options):
    """This filter's value from the address; the first option if it isn't there or is wrong."""
    value = request.GET.get(name)
    return value if value in options else next(iter(options))


def first_day(model):
    return model.objects.aggregate(first=Min("day"))["first"]


# --- The tabs ---

def overview(request, today):
    now = timezone.now()
    people = everyone(today)
    real = [p for p in people if p.real]
    members = [p for p in real if p.user]
    month, counting_from = last_days(today, MONTH), first_day(ActivityDay)
    known = lambda day, n: n if counting_from and day >= counting_from else None

    online = Counter(who[0] for who in ActivityDay.objects.filter(last_seen__gte=now - ONLINE).values_list("who", flat=True))
    seen = {(row["day"], row["guest"]): row["n"] for row in ActivityDay.objects.filter(day__gte=month[0]).values(
        "day", guest=Q(who__startswith="g")).annotate(n=Count("pk"))}
    joined = Counter(p.joined.date() for p in members)
    visitors = lambda start, end: ActivityDay.objects.filter(who__startswith="g", day__gt=start, day__lte=end).values("who").distinct().count()
    active = lambda day, group: sum(any(day - DAY * WEEK < d <= day for d in p.active) for p in group)
    new = lambda day: sum(joined[day - DAY * i] for i in range(WEEK))
    before = today - DAY * WEEK
    guests = [p for p in real if not p.user]
    split = lambda a, b: f"{a} member{'' if a == 1 else 's'} · {b} guest{'' if b == 1 else 's'}"

    tiles = [
        {"name": "Online now", "n": sum(online.values()), "sub": split(online["u"], online["g"]), "live": True,
         "tip": "People with the site on screen in the last 5 minutes. Counted by the page itself."},
        {"name": "Today", "n": seen.get((today, False), 0) + seen.get((today, True), 0), "sub": split(seen.get((today, False), 0), seen.get((today, True), 0)),
         "bars": bars({d: known(d, seen.get((d, False), 0) + seen.get((d, True), 0)) for d in month}),
         "tip": "Different people who had the site open today (UTC). Counted by the page itself, so bots are left out."},
        {"name": "Visitors", "n": visitors(before, today), "sub": f"{visitors(before - DAY * WEEK, before)} the week before" if known(before, 1) else "last 7 days",
         "bars": bars({d: known(d, seen.get((d, True), 0)) for d in month}),
         "tip": "Different browsers without an account in the last 7 days, bots left out. The bars show each day."},
        {"name": "Active", "n": active(today, real), "sub": split(active(today, members), active(today, guests)),
         "bars": bars({d: active(d, real) for d in month}),
         "tip": "Finished a game or changed something (avatar, follow, reaction, challenge, profile) in the last 7 days. Opening the site or logging in "
                "doesn't count. Each bar is the 7 days ending then. Guests are counted from the day this page went live."},
        {"name": "New members", "n": new(today), "sub": f"{new(before)} the week before", "bars": bars({d: joined[d] for d in month}),
         "tip": "Accounts made in the last 7 days, without potential bots. From the accounts table."},
        {"name": "Members", "n": len(members), "sub": f"+{len([p for p in people if p.user]) - len(members)} potential bots",
         "bars": bars({d: sum(p.joined.date() <= d for p in members) for d in month}),
         "tip": "All accounts, without potential bots. From the accounts table."},
    ]
    statuses = Counter(p.status for p in real)
    steps = [("Signed up", len(members)), ("Finished a game", sum(p.played for p in members)), ("Came back another day", sum(p.played and p.came_back for p in members))]

    # visitors and members alike: the last page of everyone who has never made a guess
    started = {p.who for p in real if "game_started" in p.actions}
    stops = Counter(origin.last_screen for origin in SignupSource.objects.exclude(last_screen="") if origin.who not in started)
    return {
        "tiles": tiles, "stops": ranking(stops)[:8],
        "statuses": [{"key": key, "name": name, "n": statuses[key], "width": 100 * statuses[key] / (len(real) or 1)} for key, name in STATUSES.items()],
        "steps": [{"name": name, "n": n, "width": 100 * n / (len(members) or 1), "percent": round(100 * n / (len(members) or 1))} for name, n in steps],
    }


def cards(request, people, today):
    """The first people of a list, ready for their cards; "Load more" asks for a longer list."""
    show = request.GET.get("show", "")
    show = min(int(show), 1000) if show.isdecimal() else PAGE_SIZE
    counting_from = first_day(ActivityDay) or today + DAY
    for person in people[:show]:
        def kind(day):
            if day in person.active:
                return "active", "played or changed something"
            if day in person.seen:
                return "seen", "only opened the site"
            if day < person.joined.date():
                return "none", "not here yet"
            return ("none", "nothing") if day >= counting_from else ("unknown", "not known")
        person.strip = [{"kind": kind(day)[0], "tip": f"{day:%b} {day.day}: {kind(day)[1]}"} for day in last_days(today, MONTH)]
        person.is_you = bool(person.user) and person.user.pk == request.user.pk
        person.joined_ago, person.last_action_ago, person.last_seen_ago = ago(person.joined), ago(person.last_action), ago(person.last_seen)
        person.online = person.last_seen and person.last_seen >= timezone.now() - ONLINE
    return {"people": people[:show], "total": len(people), "more": show + PAGE_SIZE if len(people) > show else None}


def users(request, today):
    filters = {"who": {"all": "Everyone", "members": "Members", "guests": "Guests"},
               "status": {"all": "Any status", **STATUSES},
               "sort": {"latest": "Latest action", "newest": "Newest"}}
    group, status, sort = (choice(request, name, options) for name, options in filters.items())
    people = [p for p in everyone(today) if p.real and (group == "all" or bool(p.user) == (group == "members")) and status in ("all", p.status)]
    long_ago = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)
    people.sort(key=lambda p: p.joined if sort == "newest" else p.last_action or long_ago, reverse=True)
    return {"filters": filters, **cards(request, people, today)}


PERIODS = {"7": "7 days", "30": "30 days", "90": "90 days"}


def traffic_totals(today, days, audiences):
    """Visits per day, and per kind and value. A visit is counted under one country, so the countries add up to all visits."""
    rows = TrafficCount.objects.filter(day__gt=today - DAY * days, audience__in=audiences).values_list("kind", "value", "day").annotate(n=Sum("visits"))
    per_day, per_kind = Counter(), {kind: Counter() for kind in ("country", "source", "page", "device")}
    for kind, value, day, n in rows:
        per_kind[kind]["" if value == "unknown" else value] += n
        if kind == "country":
            per_day[day] += n
    return per_day, per_kind


def day_bars(today, days, per_day):
    start = first_day(TrafficCount)
    return bars({day: per_day[day] if start and day >= start else None for day in last_days(today, days)})


def traffic(request, today):
    filters = {"audience": {"all": "Everyone", "visitor": "Visitors", "user": "Members"}, "days": PERIODS}
    audience, days = (choice(request, name, options) for name, options in filters.items())
    per_day, per_kind = traffic_totals(today, int(days), ["visitor", "user"] if audience == "all" else [audience])
    return {"filters": filters, "visits": per_day.total(), "bars": day_bars(today, int(days), per_day),
            "countries": ranking(per_kind["country"]), "sources": ranking(per_kind["source"]),
            "pages": ranking(per_kind["page"]), "devices": ranking(per_kind["device"])}


def bots(request, today):
    filters = {"days": PERIODS}
    days = int(choice(request, "days", PERIODS))
    all_days, all_kinds = traffic_totals(today, days, ["all"])
    real_days, real_kinds = traffic_totals(today, days, ["visitor", "user"])
    rest = {kind: all_kinds[kind] - real_kinds[kind] for kind in all_kinds}  # Counter subtraction never goes below zero
    guest_games = Game.objects.filter(user__username="Anonymous", date__gt=today - DAY * days)
    accounts = sorted((p for p in everyone(today) if not p.real), key=lambda p: p.joined, reverse=True)
    return {
        "filters": filters, "bars": day_bars(today, days, all_days - real_days), "countries": ranking(rest["country"])[:10], "pages": ranking(rest["page"])[:10],
        "tiles": [
            {"name": "All visits, bots included", "n": all_days.total(), "tip": "Every page opened, counted by the server. A real browser counts once a day; a bot counts each time."},
            {"name": "Unique visits, no bots", "n": real_days.total(), "tip": "Each browser once a day, after the page itself reported back. This is the number on the Traffic tab."},
            {"name": "Potential bot visits", "n": (all_days - real_days).total(), "tip": "The difference: pages opened by something that never reported back. A person who blocks scripts lands here too."},
            {"name": "Guest games without a guess", "n": guest_games.filter(number_of_tries=0).count(), "sub": f"{guest_games.filter(number_of_tries__gt=0).count()} had a guess",
             "tip": "Bots open game links, which makes a game nobody plays. From the games table, so it goes back to the start."},
        ],
        **cards(request, accounts, today),
    }


@owner_only
def stats_page(request):
    tab = choice(request, "tab", TABS)
    today = timezone.now().date()
    context = {"overview": overview, "users": users, "traffic": traffic, "bots": bots}[tab](request, today)
    filters = context.pop("filters", {})
    chosen = {name: choice(request, name, options) for name, options in filters.items()}

    def link(**change):
        return "?" + urlencode({"tab": tab, **chosen, **change})

    # the page refreshes and changes tab without reloading: htmx then only needs the inside
    whole = "HTTP_HX_REQUEST" not in request.META or "HTTP_HX_HISTORY_RESTORE_REQUEST" in request.META
    return render(request, "owner/stats.html" if whole else "owner/body.html", {
        **context, "tab": tab, "here": link(**({"show": request.GET["show"]} if "show" in request.GET else {})),
        "tabs": [{"url": f"?tab={key}", "name": name, "on": key == tab} for key, name in TABS.items()],
        "filters": [[{"url": link(**{name: value}), "name": text, "on": chosen[name] == value} for value, text in options.items()]
                    for name, options in filters.items()],
        "more": context.get("more") and link(show=context["more"]),
    })


@owner_only
def stats_map(request):
    """The country shapes, for the owner only so players never download them."""
    return HttpResponse((Path(__file__).parent / "world.json").read_bytes(), content_type="application/json")
