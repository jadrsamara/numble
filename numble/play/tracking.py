"""Saves what the owner's stats page (owner_stats.py) shows. A failure here is logged and never reaches the player."""
import logging
import re
import time
from collections import Counter
from functools import wraps
from urllib.parse import urlsplit

from django.db import connection, transaction
from django.db.models import F
from django.http import HttpResponse
from django.urls import Resolver404, resolve
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

import custom_log_handler
from .models import GAME_MODES, ActivityDay, Game, SignupSource, TrafficCount, UserAction

SAVE_EVERY = timezone.timedelta(minutes=2)
MAX_VALUES = 50  # different sources (or pages) a day; the rest count as "other"
MAX_PER_MINUTE = 60  # beacons from one IP

# log events that are also saved as actions
GAME_ACTIONS = {"game_started", "game_finished"}
ACTIONS = GAME_ACTIONS | {"avatar_saved", "look_saved", "profile_edited", "followed", "reacted", "challenge_shared", "challenge_accepted"}


def never_fails(save):
    @wraps(save)
    def wrapper(*args, **kwargs):
        try:
            with transaction.atomic():  # so a failed save can't spoil the game's own transaction
                return save(*args, **kwargs)
        except Exception:
            logging.getLogger("django").exception("Stats not saved")
    return wrapper


def who(request):
    return f"u{request.user.pk}" if request.user.is_authenticated else f"g{request.visitor}"


def audience(request):
    return "user" if request.user.is_authenticated else "visitor"


def screen(path):
    """The page at this address, as a few words: "leaderboard", "game easy". None if there's no such page."""
    try:
        match = resolve(path)
    except Resolver404:
        return None
    name = {"index": "home", "game_by_id_view": "game"}.get(match.url_name) or custom_log_handler.page_name(match).replace("_", " ")
    mode = match.kwargs.get("game_mode")
    return f"{name} {mode}" if mode in GAME_MODES else name


def source(request, referrer):
    site = (urlsplit(referrer).hostname or "").removeprefix("www.")
    return site[:80] if site and site != request.get_host().split(":")[0].removeprefix("www.") else "direct"


def country(request):
    code = custom_log_handler.visit_info(request)["country"] or ""
    return code if re.fullmatch("[A-Z]{2}", code) and code != "XX" else ""  # XX: Cloudflare doesn't know


def device(request):
    return custom_log_handler.visit_info(request)["device"]


def count_visit(request, group, page, referrer):
    today = timezone.now().date()
    rows = {"country": country(request) or "unknown", "source": source(request, referrer), "page": page, "device": device(request)}
    for kind in ("source", "page"):
        known = set(TrafficCount.objects.filter(day=today, audience=group, kind=kind).values_list("value", flat=True))
        if len(known) >= MAX_VALUES and rows[kind] not in known:
            rows[kind] = "other"
    with connection.cursor() as cursor:  # one statement, which also stays right when two visits arrive together
        cursor.execute(
            f"INSERT INTO {TrafficCount._meta.db_table} (day, audience, kind, value, visits) VALUES "
            + ", ".join(["(%s, %s, %s, %s, 1)"] * len(rows))
            + f" ON CONFLICT (day, audience, kind, value) DO UPDATE SET visits = {TrafficCount._meta.db_table}.visits + 1",
            [value for kind, name in rows.items() for value in (today, group, kind, name)])


# --- 1. Every page, bots included ---

@never_fails
def count_open(request, response):
    """Count a browser's first page of the day. Bots never pass the check below, so all of their pages count."""
    match = request.resolver_match
    if (request.method == "GET" and response.status_code == 200 and match and match.url_name not in ("health_view", "stats", "stats_map")
            and "HTTP_HX_REQUEST" not in request.META
            and request.COOKIES.get(f"seen_{audience(request)}") != str(timezone.now().date())):
        count_visit(request, "all", screen(request.path_info), request.META.get("HTTP_REFERER", ""))


# --- 2. Real browsers: the page itself reports back, which bots don't do ---

hits = Counter()


def too_many(ip):
    minute = int(time.time() // 60)
    if hits["minute"] != minute:
        hits.clear()
        hits["minute"] = minute
    hits[ip] += 1
    return hits[ip] > MAX_PER_MINUTE


@csrf_exempt  # the Origin check does the same job
@require_POST
def seen_view(request):
    """Called by every open page: when it opens, then every 2 minutes while it is on screen."""
    response = HttpResponse(status=204)
    if (custom_log_handler.is_bot(request) or request.new_visitor
            or urlsplit(request.META.get("HTTP_ORIGIN", "")).netloc != request.get_host()
            or too_many(custom_log_handler.visit_info(request)["client_ip"])):
        return response
    save_seen(request)
    opened = request.POST.get("opened") and screen(request.POST.get("path", ""))
    today, cookie = str(timezone.now().date()), f"seen_{audience(request)}"
    if opened and request.COOKIES.get(cookie) != today:
        count_browser(request, opened)
        response.set_cookie(cookie, today, max_age=60 * 60 * 24, httponly=True, samesite="Lax", secure=request.is_secure())
    return response


@never_fails
def count_browser(request, page):
    count_visit(request, audience(request), page, request.POST.get("referrer", ""))


@never_fails
def save_seen(request):
    me, now = who(request), timezone.now()
    row, new = ActivityDay.objects.get_or_create(who=me, day=now.date(), defaults={"first_seen": now, "last_seen": now})
    if not new and row.last_seen < now - SAVE_EVERY:
        ActivityDay.objects.filter(pk=row.pk).update(last_seen=now)

    page = request.POST.get("opened") and screen(request.POST.get("path", ""))
    if not page:
        return
    member = request.user.is_authenticated
    first, _ = SignupSource.objects.get_or_create(who=me, defaults={
        "country": country(request), "device": device(request),
        **({} if member else {"source": source(request, request.POST.get("referrer", "")), "page": page})})
    played = (Game.objects.filter(user=request.user, number_of_tries__gt=0) if member else UserAction.objects.filter(who=me, action="game_started")).exists()
    changes = {} if played or first.last_screen == page else {"last_screen": page}
    if not first.country and country(request):
        changes["country"] = country(request)
    if changes:
        SignupSource.objects.filter(pk=first.pk).update(**changes)


# --- 3. What players do ---

@never_fails
def save_action(request, action):
    now, key = timezone.now(), {"who": who(request), "day": timezone.now().date(), "action": action}
    if not UserAction.objects.filter(**key).update(count=F("count") + 1, last_at=now):
        UserAction.objects.create(**key, last_at=now)


@never_fails
def leave_guest(request, new_member):
    """The guest on this browser turned out to be a member, so they must not count twice: a new member takes over what
    the guest did; for an old one it is dropped."""
    for model in (SignupSource, ActivityDay, UserAction):
        guest = model.objects.filter(who=f"g{request.visitor}")
        guest.update(who=who(request)) if new_member else guest.delete()
    if new_member:
        SignupSource.objects.get_or_create(who=who(request), defaults={"country": country(request), "device": device(request)})


def log_event(request, message, event, **details):
    """Log it to New Relic, and save it for the stats page if it is something a player did."""
    custom_log_handler.log_event(request, message, event, **details)
    member = request.user.is_authenticated
    if event in ("signup", "login"):
        leave_guest(request, new_member=event == "signup")
    elif event in ACTIONS and (member or not request.new_visitor):  # without the browser id it can't be told whose it is
        if event not in GAME_ACTIONS or (not member and details["tries"]):  # giving up without a guess is not a game
            save_action(request, event)
