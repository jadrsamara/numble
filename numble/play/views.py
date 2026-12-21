from django.shortcuts import render, get_object_or_404, redirect
from django.http import Http404, HttpResponse, HttpResponseRedirect, HttpResponseNotFound, HttpResponseForbidden, HttpResponseBadRequest
from django.urls import reverse
from django.contrib.auth.models import User
from django.views.decorators.http import require_http_methods
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db import transaction
from django.db.models import F, Max, Q, prefetch_related_objects
from django.utils.http import url_has_allowed_host_and_scheme

from collections import Counter
import os
import random as _random
import datetime
import re
import requests
import json
import newrelic.agent

from secrets import token_urlsafe


from custom_log_handler import log_event
from .models import (Achievement, Avatar, Challenge, Follow, Game, Leaderboard, PastDaily, Reaction, Streak, ResetPassword, new_reactions,
                     counted_games, current_streak, dailies_won, friend_ids)
from . import achievements, avatars


# OS-backed randomness for game numbers, so answers can't be predicted from previous games.
random = _random.SystemRandom()


def safe_redirect_target(request, target, default):
    """Only allow redirects to paths on this site (prevents open redirects via ?next= / Referer)."""
    if target and url_has_allowed_host_and_scheme(
        target,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return target
    return default


base_template = "play/index.html"
base_reverse = "play:index"

GAME_TRIES_LIMIT = {
    'easy': 7, 
    'medium': 7, 
    'hard': 7, 
    'daily': 7, 
    'blind': 12,
    '2d': 7,
    'past': 7,
}
GAME_TIMEOUT = 15
LEADERBOARD_SIZE = 20
game_modes = ['easy', 'medium', 'hard', 'daily', 'blind', '2d']


def find_user(username):
    """The player with this username in any letter case, or a 404. An exact match comes first: two old accounts differ only by case."""
    found = sorted(User.objects.filter(username__iexact=username), key=lambda user: user.username != username)
    if not found:
        raise Http404
    return found[0]


def game_details(game):
    return {
        "game": game.pk, "mode": game.game_mode, "player": game.user.username, "tries": game.number_of_tries, "won": game.game_won,
        "seconds": round(game.duration.total_seconds()) if game.duration else None, "lose_reason": game.lose_reason,
        "challenge": Challenge.objects.filter(game=game).exists(),
    }


# --- Home ---

@newrelic.agent.function_trace()
def index(request):
    return render(
        request,
        base_template,
        # players without an avatar get a card to pick one, until they close it
        {"starters": [avatars.svg(avatars.starter(str(i)), 80) for i in range(len(avatars.STARTERS))]
         if request.user.is_authenticated and "no_avatar_card" not in request.COOKIES and not hasattr(request.user, "avatar") else None},
    )


@newrelic.agent.function_trace()
def about_view(request):
    return HttpResponse("made by Jad Samara\ncontact@numble.one\n")


@newrelic.agent.function_trace()
def health_view(request):
    return HttpResponse("success")


# --- User Views ---


@newrelic.agent.function_trace()
def signup_view(request):
    if request.user.is_authenticated:
        return HttpResponseRedirect(reverse(base_reverse))
    template_name = "play/regestration/signup.html"
    return render(
        request,
        template_name,
    )

 
@newrelic.agent.function_trace()
def is_valid_email(email):
    regex = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,7}\b'
    if(re.fullmatch(regex, email)):
        return True
    else:
        return False
    

@newrelic.agent.function_trace()
def is_valid_username(username):

    if not len(username) >= 3:
        return False

    regex = r'\b[a-zA-Z0-9\.\_]*\b'
    if(re.fullmatch(regex, username)):
        return True
    else:
        return False


@require_http_methods(["POST"])
@newrelic.agent.function_trace()
def signup_done_view(request):

    sign_up_template = 'play/regestration/signup.html'

    @newrelic.agent.function_trace()
    def validate(request):

        if len(request.POST["email"]) > 50 or len(request.POST["username"]) > 20:
            return render(
                request,
                sign_up_template,
                {
                    "error_message": "Email or Username exceeded the character limit",
                },
            )
        
        if len(request.POST["password"]) < 8:
            return render(
                request,
                sign_up_template,
                {
                    "error_message": "Password is less than 8 characters long",
                },
            )
        
        if not is_valid_email(request.POST["email"]):
            return render(
                request,
                sign_up_template,
                {
                    "error_message": "Email is invalid",
                },
            )
        
        if not is_valid_username(request.POST["username"]):
            return render(
                request,
                sign_up_template,
                {
                    "error_message": "Username is invalid, it should only contain: . or _",
                },
            )

        email = User.objects.filter(email__iexact=request.POST["email"])
        username = User.objects.filter(username__iexact=request.POST["username"])

        if len(list(email)) > 0:
            return render(
                request,
                sign_up_template,
                {
                    "error_message": "Email is already registered!",
                },
            )
        
        if len(list(username)) > 0:
            return render(
                request,
                sign_up_template,
                {
                    "error_message": "Username is already registered!",
                },
            )
        
        return True

    validation_result = validate(request)
    if validation_result != True:
        return validation_result

    user = User.objects.create_user(
        username=request.POST["username"],
        email=request.POST["email"],
        password=request.POST["password"],
        first_name=request.POST["firstname"],
        last_name=request.POST["lastname"],
    )

    if user is not None:
        login(request, user)
        log_event(request, 'New user created', 'signup')
        return HttpResponseRedirect(reverse(base_reverse))
    else:
        return render(
                request,
                sign_up_template,
                {
                    "error_message": "Unexpected Error!",
                },
        )


@newrelic.agent.function_trace()
def login_view(request):
    next_page = safe_redirect_target(request, request.GET.get('next'), reverse(base_reverse))

    if request.user.is_authenticated:
        return HttpResponseRedirect(next_page)
    
    template_name = "play/regestration/login.html"
    return render(
        request,
        template_name,
    )


@require_http_methods(["POST"])
@newrelic.agent.function_trace()
def login_done_view(request):
    next_page = safe_redirect_target(request, request.GET.get('next'), reverse(base_reverse))
    
    username = request.POST.get("username", "")
    password = request.POST.get("password", "")

    user = authenticate(username=username, password=password)
    if user is None and username:
        # also accept the username in any letter case, or the account's email address
        for match in User.objects.filter(Q(username__iexact=username) | Q(email__iexact=username)).exclude(username=username):
            user = user or authenticate(username=match.username, password=password)

    if user is not None:
        login(request, user)
    else:
        log_event(request, 'Failed login', 'login_failed')
        template_name = "play/regestration/login.html"
        return render(
            request,
            template_name,
            {
                "error_message": "incorrect login credentials!",
            },
        )

    log_event(request, 'New user login', 'login')
    return HttpResponseRedirect(next_page)


@login_required(login_url='/login/')
@newrelic.agent.function_trace()
def edit_profile_view(request):
    """Change name, username, email or password; only what changed is checked and saved. All but the name need the current password; the player stays logged in."""
    user = request.user
    template_name = "play/regestration/edit_profile.html"
    if request.method != "POST":
        return render(request, template_name)

    def error(message):
        return render(request, template_name, {"error_message": message}, status=400)

    first_name = request.POST.get("firstname", "").strip()
    last_name = request.POST.get("lastname", "").strip()
    email = request.POST.get("email", "").strip()
    username = request.POST.get("username", user.username).strip()
    new_password = request.POST.get("new_password", "")
    new_email = email.lower() != user.email.lower()

    if len(first_name) > 150 or len(last_name) > 150:
        return error("Name is too long")
    if username != user.username:
        if len(username) > 20 or not is_valid_username(username):
            return error("Username must be 3 to 20 letters, numbers, . or _")
        if User.objects.filter(username__iexact=username).exclude(pk=user.pk).exists():
            return error("Username is already taken!")
    if new_email and (len(email) > 50 or not is_valid_email(email)):
        return error("Email is invalid")
    if new_email and User.objects.filter(email__iexact=email).exists():
        return error("Email is already registered!")
    # these are what you log in with (and the email can reset the password), so an unlocked device isn't enough
    if (new_password or new_email or username != user.username) and not user.check_password(request.POST.get("current_password", "")):
        return error("Enter your current password to change your username, email or password")
    if new_password:
        if len(new_password) < 8:
            return error("Password is less than 8 characters long")
        user.set_password(new_password)

    changed = {"first_name": first_name, "last_name": last_name, "username": username, "email": email}
    changed = {field: value for field, value in changed.items() if value != getattr(user, field)}
    for field, value in changed.items():
        setattr(user, field, value)
    user.save(update_fields=[*changed, *(["password"] if new_password else [])])
    if new_password:
        update_session_auth_hash(request, user)  # keep this session logged in

    log_event(request, 'User profile edited', 'profile_edited')
    return HttpResponseRedirect(reverse("play:user_profile", kwargs={"username": user.username}))


@login_required(login_url='/login/')
@newrelic.agent.function_trace()
def avatar_view(request):
    """Build or change your avatar; premium parts need the badge shown next to them."""
    earned, _ = achievements.evaluate(request.user)
    if request.method == "POST":
        ready_made = request.POST.get("starter")  # picked on the main page's card
        parts = avatars.starter(ready_made) if ready_made else avatars.clean(request.POST, earned)
        if parts is None:
            return HttpResponseBadRequest()
        Avatar.objects.update_or_create(user=request.user, defaults={"parts": parts})
        log_event(request, 'Avatar saved', 'avatar_saved', starter=ready_made)
        if ready_made:
            return HttpResponse(status=204)
        return HttpResponseRedirect(reverse("play:user_profile", kwargs={"username": request.user.username}))

    current = (avatars.starter(request.GET.get("starter"))
               or getattr(getattr(request.user, "avatar", None), "parts", avatars.DEFAULT))
    return render(request, "play/avatar.html", {
        "editor": avatars.choices(earned, current, request.GET.get("tab")),
        "preview": avatars.svg(current, 140),
        "looks": avatars.looks(request.user, earned),
    })


@login_required(login_url='/login/')
@newrelic.agent.function_trace()
def avatar_preview_view(request):
    """The open tab redrawn for the parts picked so far (on every change and tab switch), a random look or a saved one."""
    earned, _ = achievements.evaluate(request.user)
    if "look" in request.GET:
        parts = get_object_or_404(request.user.looks, pk=request.GET["look"]).parts
    else:
        parts = avatars.randomize(earned) if "random" in request.GET else avatars.clean(request.GET)
    if parts is None:
        return HttpResponseBadRequest()
    return render(request, "play/avatar_panels.html", {
        "editor": avatars.choices(earned, parts, request.GET.get("tab")),
        "preview": avatars.svg(parts, 140),
        "oob": True,
    })


@require_http_methods(["POST"])
@login_required(login_url='/login/')
@newrelic.agent.function_trace()
def looks_view(request):
    """Save what's in the editor as a look, or delete one; answers with the row of looks."""
    earned, _ = achievements.evaluate(request.user)
    if "delete" in request.POST:
        get_object_or_404(request.user.looks, pk=request.POST["delete"]).delete()
    else:
        parts = avatars.clean(request.POST, earned)
        if parts is None or not avatars.looks(request.user, earned)["room"]:
            return HttpResponseBadRequest()
        request.user.looks.get_or_create(parts=parts)
        log_event(request, 'Look saved', 'look_saved')
    return render(request, "play/avatar_looks.html", {"looks": avatars.looks(request.user, earned)})


@newrelic.agent.function_trace()
def achievements_view(request, username):
    """Earned achievements, hardest first; on your own page also the rest (greyed) and your progress."""
    profile_user = find_user(username)
    found, stats = achievements.evaluate(profile_user) if profile_user.username != 'Anonymous' else ({}, {})
    is_same_user = request.user == profile_user
    rows = achievements.progress(found, stats)
    return render(request, "play/achievements.html", {
        "profile_user": profile_user,
        "rows": rows if is_same_user else [row for row in rows if row["tier"]],  # others: earned only
        "is_same_user": is_same_user,
    })


@newrelic.agent.function_trace()
def achievement_view(request, username, code):
    """One achievement: what it is, every tier, what each unlocks, and (on your own page) your progress."""
    profile_user = find_user(username)
    if code not in achievements.FAMILY:  # event badges have no page of their own; their tile says it all
        return redirect("play:achievements_view", profile_user.username) if code.startswith("ev_") else HttpResponseNotFound()
    found, stats = achievements.evaluate(profile_user) if profile_user.username != 'Anonymous' else ({}, {})
    family = achievements.detail(code, found, stats)
    parts = avatars.unlocks(code)
    dates = dict(Achievement.objects.filter(user=profile_user, code=code).values_list("tier", "earned_at"))
    for tier in family["tiers"]:
        earned_at = dates.get(tier["tier"]) or (tier["earned"] and achievements.earned_while_away(profile_user, code, tier["tier"]))
        tier.update(unlocks=parts.get(tier["tier"], []), earned_at=earned_at)
    return render(request, "play/achievement.html", {
        "profile_user": profile_user,
        "family": family,
        "is_same_user": request.user == profile_user,
    })


@newrelic.agent.function_trace()
def stats_view(request, username):
    """A player's numbers per mode, how many tries their wins take, and a calendar of dailies."""
    profile_user = find_user(username)
    games = list(counted_games().filter(user=profile_user, game_completed=True)
                 .only("game_mode", "game_won", "number_of_tries", "duration", "date"))

    modes = []
    for mode in game_modes:
        played = [g for g in games if g.game_mode == mode]
        wins = [g for g in played if g.game_won]
        if played:
            modes.append({
                "mode": mode, "played": len(played), "won": len(wins), "percent": round(100 * len(wins) / len(played)),
                "best": min(wins, key=lambda g: (g.number_of_tries, g.duration or datetime.timedelta.max), default=None),
                "average": round(sum(g.number_of_tries for g in wins) / len(wins), 1) if wins else None,
            })

    # how many tries the wins in one mode took (the mode with the most wins unless one is picked)
    mode = request.GET.get("mode")
    if mode not in [m["mode"] for m in modes]:
        mode = max(modes, key=lambda m: (m["won"], m["played"]))["mode"] if modes else "easy"
    counts = Counter(g.number_of_tries for g in games if g.game_mode == mode and g.game_won)
    most = max(counts.values(), default=1)
    spread = [{"tries": n, "count": counts[n], "percent": round(100 * counts[n] / most)}
              for n in range(1, GAME_TRIES_LIMIT[mode] + 1)]

    # the last 26 weeks of play, a column per week starting on Monday: the more wins that day, the greener
    today = timezone.now().date()
    start = today - datetime.timedelta(days=today.weekday() + 7 * 25)
    played, wins = Counter(g.date for g in games), Counter(g.date for g in games if g.game_won)
    calendar = [{"date": day, "played": played[day], "wins": wins[day], "today": day == today,
                 "level": sum(wins[day] >= n for n in (1, 2, 4, 7))}
                for day in (start + datetime.timedelta(days=n) for n in range((today - start).days + 1))]

    return render(request, "play/stats.html", {
        "profile_user": profile_user, "modes": modes, "mode": mode, "spread": spread, "calendar": calendar,
        "days_played": sum(1 for day in calendar if day["played"]),
    })


@require_http_methods(["POST"])
@login_required(login_url='/login/')
@newrelic.agent.function_trace()
def follow_view(request, username):
    """Follow a player, or unfollow if you already do."""
    other = find_user(username)
    if other == request.user or other.username == 'Anonymous':
        return HttpResponseBadRequest()
    follow, created = Follow.objects.get_or_create(follower=request.user, following=other)
    if created:
        log_event(request, 'Player followed', 'followed', player=other.username)
    else:
        follow.delete()
    return HttpResponseRedirect(reverse("play:user_profile", kwargs={"username": other.username}))


@require_http_methods(["POST"])
@login_required(login_url='/login/')
@newrelic.agent.function_trace()
def remove_follower_view(request, username):
    Follow.objects.filter(follower=find_user(username), following=request.user).delete()
    return HttpResponseRedirect(reverse("play:followers_view", kwargs={"username": request.user.username}))


@newrelic.agent.function_trace()
def follow_list_view(request, username, followers):
    """Who follows `username` (followers=True), or whom they follow, latest first; friends and your new followers are marked."""
    profile_user = find_user(username)
    new = []
    if followers:
        follows = Follow.objects.filter(following=profile_user).select_related("follower__avatar").order_by("-created_at", "-pk")
        if request.user == profile_user:
            new = [f.pk for f in follows if not f.seen]
            Follow.objects.filter(pk__in=new).update(seen=True)
        people = [{"user": f.follower, "new": f.pk in new, "when": f.created_at} for f in follows]
    else:
        follows = Follow.objects.filter(follower=profile_user).select_related("following__avatar").order_by("-created_at", "-pk")
        people = [{"user": f.following} for f in follows]
    return render(request, "play/follow_list.html", {
        "profile_user": profile_user,
        "followers": followers,
        "people": people,
        "friends": friend_ids(profile_user),
    })


@login_required(login_url='/login/')
@newrelic.agent.function_trace()
def feed_view(request):
    """The last two weeks of wins, losses and new badges from the players you follow, with their 👏
    (your own show up once someone claps for them). Those with new reactions come first, the latest reaction on top."""
    since = timezone.now().date() - datetime.timedelta(days=14)
    followed = list(Follow.objects.filter(follower=request.user).values_list("following_id", flat=True))
    shown = Q(user__in=followed) | Q(user=request.user, reaction__isnull=False)
    new = {"game": {}, "achievement": {}}  # the reactions you haven't seen, per game and badge
    unseen = list(new_reactions(request.user).select_related("user").order_by("pk"))
    for r in unseen:
        new["game" if r.game_id else "achievement"].setdefault(r.game_id or r.achievement_id, []).append(r)

    games = Game.objects.filter(game_completed=True).select_related("user__avatar").order_by("-pk")
    games = [*games.filter(pk__in=new["game"]), *games.filter(shown, date__gte=since).exclude(pk__in=new["game"]).distinct()[:50]]
    badges = Achievement.objects.filter(game__isnull=False).select_related("user__avatar", "game").order_by("-game_id")
    badges = [*badges.filter(pk__in=new["achievement"]),
              *badges.filter(shown, game__date__gte=since).exclude(pk__in=new["achievement"]).distinct()[:50]]

    def finished(game):
        return utc_datetime(game.date, game.start_time) + (game.duration or datetime.timedelta())

    items = [{"when": finished(g), "user": g.user, "game": g, "clap": ("game", g.pk)} for g in games]
    items += [{"when": finished(a.game), "user": a.user, "badge": achievements.badge(a.code, a.tier), "game": a.game,
               "clap": ("achievement", a.pk)} for a in badges]
    for item in items:
        kind, pk = item["clap"]
        item["new"] = new[kind].get(pk, [])
    items.sort(key=lambda item: (item["new"][-1].pk if item["new"] else 0, item["when"]), reverse=True)
    items = items[:50]
    add_reactions(items, request.user)
    Reaction.objects.filter(pk__in=[r.pk for r in unseen]).update(seen=True)
    return render(request, "play/feed.html", {"items": items, "follows_anyone": bool(followed), "emojis": Reaction.EMOJIS})



def add_reactions(items, user):
    """Give each feed item its reactions, grouped by emoji (with who), and `user`'s own emoji."""
    ids = {kind: [pk for k, pk in (i["clap"] for i in items) if k == kind] for kind in ("game", "achievement")}
    found = {}
    for game_id, achievement_id, emoji, name in (Reaction.objects.filter(Q(game__in=ids["game"]) | Q(achievement__in=ids["achievement"]))
                                                 .values_list("game_id", "achievement_id", "emoji", "user__username")):
        found.setdefault(("game", game_id) if game_id else ("achievement", achievement_id), []).append((emoji, name))
    for item in items:
        reactions = found.get(item["clap"], [])
        item["mine"] = next((emoji for emoji, name in reactions if name == user.username), None)
        item["reactions"] = [{"emoji": e, "names": [n for emoji, n in reactions if emoji == e]}
                             for e in Reaction.EMOJIS if any(emoji == e for emoji, n in reactions)]


@require_http_methods(["POST"])
@login_required(login_url='/login/')
@newrelic.agent.function_trace()
def clap_view(request):
    """React to someone else's finished game or badge: the same emoji again takes it back. Answers with the new reactions."""
    kind = "game" if "game" in request.POST else "achievement"
    pk, emoji = request.POST.get(kind, ""), request.POST.get("emoji", "👏")
    if not pk.isdecimal() or emoji not in Reaction.EMOJIS:
        return HttpResponseBadRequest()
    target = get_object_or_404(Game.objects.filter(game_completed=True) if kind == "game" else Achievement.objects, pk=pk)
    if target.user == request.user:
        return HttpResponseForbidden()
    reaction = Reaction.objects.filter(user=request.user, **{kind: target}).first()
    if reaction and reaction.emoji == emoji:
        reaction.delete()
    else:
        Reaction.objects.update_or_create(user=request.user, **{kind: target}, defaults={"emoji": emoji, "seen": False})
        log_event(request, 'Reaction sent', 'reacted', emoji=emoji, on=kind, player=target.user.username)
    item = {"user": target.user, "clap": (kind, target.pk)}
    add_reactions([item], request.user)
    return render(request, "play/clap.html", {"item": item, "emojis": Reaction.EMOJIS})

@newrelic.agent.function_trace()
def logout_view(request):
    if request.user.is_authenticated:
        logout(request)
    return HttpResponseRedirect(reverse(base_reverse))


# --- App Views ---


# @login_required(login_url='/login/')
@newrelic.agent.function_trace()
def play_view(request):

    template_name = "play/play.html"

    return render(
        request,
        template_name,
    )


@newrelic.agent.function_trace()
def generate_numbers_by_seed(seed, number_of_digits):
    # Dedicated seeded generator: produces the exact same daily number as before,
    # without resetting the shared module-level random state used elsewhere.
    random_with_seed = _random.Random(seed)
    numbers = list(range(10))
    random_with_seed.shuffle(numbers)
    return numbers[:number_of_digits]


@newrelic.agent.function_trace()
def get_a_new_game_number(game_mode, request):
    number_pool = [1, 2, 3, 4, 5, 6, 7, 8, 9, 0]
    if game_mode in ['easy', 'blind', '2d', 'past']:
        game_number = random.sample(number_pool, 4)
        return ''.join(str(num) for num in game_number)
    if game_mode == 'medium':
        game_number = random.sample(number_pool, 5)
        return ''.join(str(num) for num in game_number)
    if game_mode == 'hard':
        game_number = random.sample(number_pool, 6)
        return ''.join(str(num) for num in game_number)
    if game_mode == 'daily' and request.user.is_anonymous:
        game_number = generate_numbers_by_seed(int(str((datetime.datetime.now(datetime.timezone.utc).date())).replace('-', '')), number_of_digits=4)
        return ''.join(str(num) for num in game_number)
    if game_mode == 'daily' and not request.user.is_anonymous:
        game_number = random.sample(number_pool, 4)
        return ''.join(str(num) for num in game_number)
    

@newrelic.agent.function_trace()
def get_2d_game_number2(number):
    number_pool = [1, 2, 3, 4, 5, 6, 7, 8, 9, 0]
    pivot_point_values = list(range(4))
    pivot_point = random.sample(pivot_point_values, 1)[0]
    pivoted_num = int(number[pivot_point])
    number_pool.remove(pivoted_num)
    number2 = random.sample(number_pool, 3)
    number2.insert(pivot_point, pivoted_num)
    return ''.join(str(num) for num in number2) , pivot_point


@newrelic.agent.function_trace()
def get_user_from_request(request) -> User:
    if request.user.is_anonymous:
        try:
            return User.objects.get(username='Anonymous')
        except User.DoesNotExist:
            return User.objects.create_user(
                username='Anonymous',
                email='anon@anon',
                password=os.environ['AnonUserPass'],
                first_name='',
                last_name='',
            )
    else:
        return request.user


# @login_required(login_url='/login/')
@newrelic.agent.function_trace()
def game_view(request, game_mode):
    """
    Creates a new game if user has no current games
    Redirects to the new / unfinished game
    """

    if game_mode not in game_modes:
        return HttpResponseNotFound()
    
    user = get_user_from_request(request)

    if not request.user.is_anonymous:
        game = Game.objects.filter(user=user, game_completed=False, game_mode=game_mode, challenge__isnull=True).first()
    else: 
        game = None

    if game_mode == 'daily' and not request.user.is_anonymous:
        game = Game.objects.filter(user=user, date=timezone.now().date(), game_mode=game_mode).first()

    # an unfinished game whose time ran out is lost; start a fresh one (one daily per day stays)
    if game is not None and time_out_if_expired(game, request) and game_mode != 'daily':
        game = None

    if game_mode == '2d' and game == None:

        number1 = get_a_new_game_number(game_mode, request)
        number2, pivot = get_2d_game_number2(number1)

        if game_mode == '2d':
            game = Game.objects.create_2d_game(
            user = user,
            game_mode = game_mode, 
            number = number1,
            number2 = number2,
            pivot = pivot,
            expire_duration = GAME_TIMEOUT,
        )
                
    if game == None:
        game = Game.objects.create_game(
            user = user,
            game_mode = game_mode, 
            number = get_a_new_game_number(game_mode, request),
            expire_duration = GAME_TIMEOUT,
        )

    return HttpResponseRedirect(reverse("play:game_by_id_view", kwargs={"game_mode":game_mode, "game_id":game.pk}))


CHALLENGE_MODES = ['easy', 'medium', 'hard', 'blind', '2d']
ARCHIVE_DAYS = 30


def open_game(game):
    return HttpResponseRedirect(reverse("play:game_by_id_view", kwargs={"game_mode": game.game_mode, "game_id": game.pk}))


@login_required(login_url='/login/')
@newrelic.agent.function_trace()
def challenge_view(request, game_id):
    """Play the same puzzle as a finished game, from a link its player shared (once per player)."""
    original = puzzle_original(game_id)
    if original.user == request.user:
        return open_game(original)
    game = Game.objects.filter(challenge__original=original, user=request.user).first()
    if game is None:
        if original.game_mode == '2d':
            game = Game.objects.create_2d_game(request.user, '2d', original.number, original.number2, original.pivot, GAME_TIMEOUT)
        else:
            game = Game.objects.create_game(request.user, original.game_mode, original.number, GAME_TIMEOUT)
        Challenge.objects.create(original=original, game=game)
        log_event(request, 'Challenge accepted', 'challenge_accepted', mode=game.game_mode, game=game.pk, player=original.user.username)
    return open_game(game)


def puzzle_original(game_id):
    """The first finished game of a challenge puzzle, from any game played on it."""
    game = get_object_or_404(Game, pk=game_id, game_completed=True, game_mode__in=CHALLENGE_MODES)
    challenge = Challenge.objects.filter(game=game).select_related("original").first()
    return challenge.original if challenge else game


@login_required(login_url='/login/')
def challenge_shared_view(request, game_id):
    """Called when a player presses the button that shares a challenge, only to count it."""
    log_event(request, 'Challenge shared', 'challenge_shared', game=game_id)
    return HttpResponse(status=204)


def ranked_games(original, request):
    """Everyone's game on a challenge puzzle, best first."""
    games = [original] + [c.game for c in original.challenges.all()]
    for game in games:
        time_out_if_expired(game, request)
    return sorted(games, key=lambda g: (not g.game_won, not g.game_completed, g.number_of_tries, g.duration or datetime.timedelta.max))


def challenge_history(player, request, limit):
    """The challenges `player` took, and their puzzles that others took, latest first."""
    puzzles = Game.objects.filter(Q(user=player, challenges__isnull=False) | Q(challenges__game__user=player)).values("pk")
    history = []
    for original in (Game.objects.filter(pk__in=puzzles).annotate(latest=Max("challenges")).order_by("-latest")
                     .select_related("user__avatar").prefetch_related("challenges__game__user__avatar")[:limit]):
        games = ranked_games(original, request)
        mine = next(g for g in games if g.user_id == player.pk)
        history.append({"original": original, "mine": mine, "place": games.index(mine) + 1, "players": len(games),
                        "others": [g.user for g in games if g != mine],
                        "won": mine == games[0] and mine.game_won and all(g.game_completed for g in games)})
    return history


@newrelic.agent.function_trace()
def challenges_view(request, username):
    profile_user = find_user(username)
    return render(request, "play/challenges.html", {"profile_user": profile_user, "challenges": challenge_history(profile_user, request, 20)})


@login_required(login_url='/login/')
@newrelic.agent.function_trace()
def challenge_board_view(request, game_id):
    """A challenge puzzle's results, best first, with its link to send to friends."""
    original = puzzle_original(game_id)
    prefetch_related_objects([original], "challenges__game__user__avatar")
    games = ranked_games(original, request)
    return render(request, "play/challenge_board.html", {
        "original": original, "games": games, "played": any(g.user == request.user for g in games),
        "link": request.build_absolute_uri(reverse("play:challenge_view", args=[original.pk])),
    })

def archive_days():
    today = timezone.now().date()
    return [today - datetime.timedelta(days=n) for n in range(1, ARCHIVE_DAYS + 1)]


@login_required(login_url='/login/')
@newrelic.agent.function_trace()
def daily_archive_view(request):
    """The last 30 days' dailies (the one guests got that day), to replay once each, for fun."""
    days = archive_days()
    played = {p.day: p.game for p in PastDaily.objects.filter(game__user=request.user, day__in=days).select_related("game")}
    return render(request, "play/daily_archive.html", {"days": [{"day": day, "game": played.get(day)} for day in days]})


@login_required(login_url='/login/')
@newrelic.agent.function_trace()
def past_daily_view(request, day):
    day = next((d for d in archive_days() if d.isoformat() == day), None)
    if day is None:
        return HttpResponseNotFound()
    past = PastDaily.objects.filter(game__user=request.user, day=day).select_related("game").first()
    if past:
        return open_game(past.game)
    number = ''.join(str(n) for n in generate_numbers_by_seed(int(day.strftime('%Y%m%d')), number_of_digits=4))
    game = Game.objects.create_game(request.user, 'past', number, GAME_TIMEOUT)
    PastDaily.objects.create(game=game, day=day)
    log_event(request, 'Past daily opened', 'past_daily_opened', game=game.pk, day=str(day))
    return open_game(game)


def utc_datetime(date, time):
    return datetime.datetime.combine(date=date, time=time, tzinfo=datetime.timezone.utc)


@newrelic.agent.function_trace()
def time_out_if_expired(game, request):
    """Mark an unfinished game as lost once its time is up. Returns True if it timed out now."""
    expire_time = utc_datetime(game.expire_date, game.expire_time)
    if game.game_completed or expire_time >= timezone.now():
        return False

    game.game_completed = True
    game.finish_time = timezone.now()
    game.duration = expire_time - utc_datetime(game.date, game.start_time)
    game.lose_reason = 'Timed out'
    game.game_won = False
    game.save()

    log_event(request, f'{game.game_mode} game lost', 'game_timed_out', **game_details(game))
    return True


# @login_required(login_url='/login/')
@newrelic.agent.function_trace()
def game_by_id_view(request, game_mode, game_id):

    game = Game.objects.filter(pk=game_id, game_mode=game_mode).first()
    
    if game == None:
        return HttpResponseNotFound()
        
    time_out_if_expired(game, request)
    can_current_request_user_play = not game.game_completed and ((game.user == request.user) or ((game.user.username == 'Anonymous') and (request.user.is_anonymous)))

    # The clock starts when the board appears, not when the game was made (same day only, so the date stays right)
    if can_current_request_user_play and game.number_of_tries == 0 and timezone.now().date() == game.date:
        game.start_time = timezone.now()
        game.save(update_fields=["start_time"])

    tries = []
    last_try = None
    for i in range(1, GAME_TRIES_LIMIT[game_mode] + 1):
        game_try = game.tries.get(f"try{i}")
        if game_try is None:
            break
        tries.append(game_try)
        last_try = game_try

    tries2 = []
    last_try2 = None
    if game.tries2 is not None:
        for i in range(1, GAME_TRIES_LIMIT[game_mode] + 1):
            game_try2 = game.tries2.get(f"try{i}")
            if game_try2 is None:
                break
            tries2.append(game_try2)
            last_try2 = game_try2

    if game_mode == 'blind':
        template_name = "play/game_blind.html"
    elif game_mode == '2d':
        template_name = "play/game_2d.html"
    else:
        template_name = "play/game.html"

    return render(
        request,
        template_name,
        {
            "game_tries": tries,
            "game_tries2": tries2,
            "game_tries_range": range(len(tries)),
            "game_last_try": last_try,
            "game_last_try2": last_try2,
            "game_mode_range": range(len(get_a_new_game_number(game_mode, request))),
            "game_mode_len": len(get_a_new_game_number(game_mode, request)),
            "GAME_TRIES_LIMIT": GAME_TRIES_LIMIT[game_mode],
            "can_current_request_user_play": can_current_request_user_play,
            "game": game,
        },
    )


@newrelic.agent.function_trace()
def game_won_options(game: Game, user: User, game_mode: str, request):
    
    if user.username == 'Anonymous':
        return

    @newrelic.agent.function_trace()
    def user_game_streak():
        streak = Streak.objects.filter(user=user).first()

        if streak == None:
            streak = Streak.objects.create_streak(user=user)
            log_event(request, 'player has no streak', 'streak_started', streak=streak.streak)
            return

        if streak.date == timezone.now().date():
            log_event(request, 'player has extended their streak', 'streak_extended', streak=streak.streak + 1)
            streak.date = timezone.now().date() + timezone.timedelta(days=1)
            streak.streak = F("streak") + 1
            streak.save()
            return

        if streak.date - timezone.timedelta(days=1) >= timezone.now().date():
            log_event(request, 'no action, player already has a streak for today', 'streak_unchanged', streak=streak.streak)
            return
        
        log_event(request, 'reset streak to 1', 'streak_reset', streak=1, lost=streak.streak)
        streak.date = timezone.now() + timezone.timedelta(days=1)
        streak.streak = 1
        streak.save()
        return
    
    user_game_streak()

    # top 20 by fewest tries, then fastest; on a tie the earlier entry stays ahead
    entries = sorted(Leaderboard.objects.filter(game_mode=game_mode).select_related('game'), key=lambda e: e.rank)
    ranked = sorted([(e.game, e) for e in entries] + [(game, None)], key=lambda pair: (pair[0].number_of_tries, pair[0].duration))
    for rank, (_, entry) in enumerate(ranked, start=1):
        if entry is None:
            if rank <= LEADERBOARD_SIZE:
                Leaderboard.objects.create_leaderboard_item(game, user, game_mode, rank)
        elif rank > LEADERBOARD_SIZE:
            entry.delete()
        elif entry.rank != rank:
            entry.rank = rank
            entry.save(update_fields=['rank'])


@require_http_methods(["POST"])
@newrelic.agent.function_trace()
def game_forfeit_view(request, game_mode, game_id):
    
    user = get_user_from_request(request)
    game = Game.objects.filter(pk=game_id, user=user, game_mode=game_mode).first()
    
    if game == None:
        return HttpResponseNotFound()
    
    if game.game_completed:
        # return HttpResponseRedirect(reverse("play:game_by_id_view", kwargs={"game_mode":game_mode, "game_id":game_id}))
        return htmx_game_submit(request, game)

    if time_out_if_expired(game, request):
        return htmx_game_submit(request, game)

    game.game_completed = True
    game.finish_time = timezone.now()
    game.duration = timezone.now() - utc_datetime(game.date, game.start_time)
    game.lose_reason = 'Game forfeited'
    game.game_won = False

    game.save()

    log_event(request, f'{game.game_mode} game lost', 'game_finished', **game_details(game))

    return htmx_game_submit(request, game, new_badges=award_if_player(user, game))


def for_fun(game):
    """Past dailies and challenge games count for nothing: no streak, leaderboard or badges."""
    return game.game_mode == 'past' or Challenge.objects.filter(game=game).exists()


def award_if_player(user, game):
    """Badges this finished game earned (guests don't collect badges)."""
    if not game.game_completed or user.username == 'Anonymous' or for_fun(game):
        return []
    return achievements.award(user, game)


@newrelic.agent.function_trace()
def htmx_game_submit(request, game, new_badges=()):

    tries = []
    last_try = '0000'
    for i in range(1, GAME_TRIES_LIMIT[game.game_mode] + 1):
        game_try = game.tries.get(f"try{i}")
        if game_try is None:
            break
        tries.append(game_try)
        last_try = game_try

    tries2 = []
    last_try2 = None
    if game.tries2 is not None:
        for i in range(1, GAME_TRIES_LIMIT[game.game_mode] + 1):
            game_try2 = game.tries2.get(f"try{i}")
            if game_try2 is None:
                break
            tries2.append(game_try2)
            last_try2 = game_try2


    if game.game_mode == 'blind':
        template_name = 'play/htmx-blind-game-submit.html'
    elif game.game_mode == '2d':
        template_name = 'play/htmx-game-2d-submit.html'
    else:
        template_name = 'play/htmx-game-submit.html'

    return render(
        request,
        template_name,
        {
            "game_tries": tries,
            "game_tries2": tries2,
            "game_tries_range": range(len(game.tries)),
            "game_mode_range": range(len(game.number)),
            "game_mode_len": len(game.number),
            "game": game,
            "game_last_try": last_try,
            "game_last_try2": last_try2,
            "new_badges": new_badges,
        }
    )


@require_http_methods(["POST"])
@newrelic.agent.function_trace()
@transaction.atomic
def game_submit_view(request, game_mode, game_id):

    user = get_user_from_request(request)

    # row lock: two submits arriving at the same time can't both count
    game = Game.objects.select_for_update().filter(pk=game_id, user=user, game_mode=game_mode).first()

    if game == None:
        return HttpResponseNotFound()

    if game.game_completed:
        # return HttpResponseRedirect(reverse("play:game_by_id_view", kwargs={"game_mode":game_mode, "game_id":game_id}))
        return htmx_game_submit(request, game)

    # a guess resent on a bad connection carries a try number that was already counted
    try_number = request.POST.get("try_number")
    if try_number is not None and try_number != str(game.number_of_tries + 1):
        return htmx_game_submit(request, game)

    if time_out_if_expired(game, request):
        return htmx_game_submit(request, game)

    def read_digits(name, fallback=None):
        """One digit per cell (Arabic-Indic digits count too); None if any cell isn't a single digit."""
        digits = ''
        for i in range(len(game.number)):
            key = f"{name}{i}"
            if key not in request.POST and fallback:
                key = f"{fallback}{i}"
            cell = request.POST.get(key, '')
            if len(cell) != 1 or not cell.isdecimal():
                return None
            digits += str(int(cell))
        return digits

    new_number_try = read_digits("input_cell")
    # 2D: the vertical number shares its pivot cell with the horizontal one
    new_number2_try = read_digits("input_cell2_", fallback="input_cell") if game_mode == '2d' else ''
    if new_number_try is None or new_number2_try is None:
        return HttpResponseBadRequest()

    game.number_of_tries += 1
    game.tries[f"try{game.number_of_tries}"] = new_number_try
    won = game.number == new_number_try
    if game_mode == '2d':
        game.tries2[f"try{game.number_of_tries}"] = new_number2_try
        won = won and game.number2 == new_number2_try

    if game.number_of_tries == 1:
        log_event(request, 'First guess made', 'game_started', **game_details(game))

    if game.number_of_tries >= GAME_TRIES_LIMIT[game_mode] or won:
        game.game_completed = True
        game.finish_time = timezone.now()
        game.duration = timezone.now() - utc_datetime(game.date, game.start_time)

        if won:
            game.game_won = True
            if not for_fun(game):
                game_won_options(game, user, game_mode, request)
            log_event(request, f'{game.game_mode} game won', 'game_finished', **game_details(game))
        else:
            game.lose_reason = 'No more tries left'
            log_event(request, f'{game.game_mode} game lost', 'game_finished', **game_details(game))
    
    game.save()

    return htmx_game_submit(request, game, new_badges=award_if_player(user, game))


@newrelic.agent.function_trace()
def user_profile(request, username):

    profile_user = find_user(username)

    is_same_user = False
    if request.user == profile_user:
        is_same_user = True

    game_history = Game.objects.filter(user=profile_user, game_completed=True).order_by("-pk")[:5]

    template_name = "play/user_profile.html"

    profile_initials = (profile_user.first_name[0] if len(profile_user.first_name)>0 else '') + (profile_user.last_name[0] if len(profile_user.last_name)>0 else '')
    if profile_initials == '':
        profile_initials = profile_user.username[0]

    total_games = counted_games().filter(user=profile_user, game_completed=True).count()
    games_won = counted_games().filter(user=profile_user, game_completed=True, game_won=True).count()
    games_lost = total_games - games_won

    is_history_empty = len(game_history) == 0

    player_stats = {
        "games_played": total_games,
        "games_won": games_won,
        "games_lost": games_lost,
    }

    # the shared guest account collects no badges
    found, stats = achievements.evaluate(profile_user) if profile_user.username != 'Anonymous' else ({}, {})

    return render(
        request,
        template_name,
        {
            "badges": achievements.badges(found)[:16],  # the hardest; CSS shows as many as fit in one or two rows
            "is_same_user": is_same_user,
            "profile_user": profile_user,
            "game_history": game_history,
            "challenges": challenge_history(profile_user, request, 3),
            "profile_initials": profile_initials,
            "followers_count": Follow.objects.filter(following=profile_user).count(),
            "following_count": Follow.objects.filter(follower=profile_user).count(),
            "is_following": request.user.is_authenticated and Follow.objects.filter(follower=request.user, following=profile_user).exists(),
            "follows_you": request.user.is_authenticated and Follow.objects.filter(follower=profile_user, following=request.user).exists(),
            "player_stats": player_stats,
            "is_history_empty": is_history_empty,
            "streak": current_streak(profile_user),
            "daily_games": dailies_won(profile_user),
        },
    )

@newrelic.agent.function_trace()
def leaderboard_view(request):

    template_name = "play/leaderboard.html"

    Leaderboard_game_modes = game_modes[:]

    request_game_mode = request.GET.get('game_mode')

    @newrelic.agent.function_trace()
    def return_top_games(request_game_mode):
        if request_game_mode not in Leaderboard_game_modes:
            request_game_mode = 'easy'
        top_games = Leaderboard.objects.filter(game_mode=request_game_mode).select_related('game', 'user__avatar')
        return top_games, request_game_mode
    
    top_games, request_game_mode = return_top_games(request_game_mode)

    # friends only: you and the players you follow who follow you back (ranks stay the global ones)
    friends_only = request.GET.get('friends') == '1' and request.user.is_authenticated
    if friends_only:
        top_games = top_games.filter(user_id__in=friend_ids(request.user) | {request.user.pk})

    top_games = sorted(list(top_games), key=lambda x: x.rank, reverse=False)

    Leaderboard_game_modes.remove(request_game_mode)

    is_list_empty = len(top_games) == 0
    
    return render(
        request,
        template_name,
        {
            "is_list_empty": is_list_empty,
            "top_games": top_games,
            "game_mode": request_game_mode,
            "other_modes": Leaderboard_game_modes,
            "friends_only": friends_only,
        }
    )



@newrelic.agent.function_trace()
def password_reset_view(request):

    if request.user.is_authenticated:
        return HttpResponseRedirect(reverse(base_reverse))
    
    template_name = 'play/password-reset/password-reset.html'

    try:
        email_or_username = request.POST["email_or_username"]
    except KeyError:
        email_or_username = False

    if not email_or_username:
        return render(
            request,
            template_name,
        )
    
    error = send_reset_password_email_if_eligible(request)

    if error:
        return render(
            request,
            template_name,
            {
                "email_or_username": email_or_username,
                "error_message": error,
            }
        )

    return render(
        request,
        template_name,
        {
            "email_or_username": email_or_username,
            "disabled": "disabled",
            "disabled_color": "gray",
        }
    )


@newrelic.agent.function_trace()
def send_reset_password_email_if_eligible(request):

    if not 50 >= len(request.POST["email_or_username"]) >= 3:
        return 'The entered Email / Username is invalid'
    
    if not is_valid_email(request.POST["email_or_username"]) and not is_valid_username(request.POST["email_or_username"]):
        return 'The entered Email / Username is invalid'

    # any letter case, but an exact match comes first
    typed = request.POST["email_or_username"]
    user = (User.objects.filter(username=typed).first() or User.objects.filter(email=typed).first()
            or User.objects.filter(Q(username__iexact=typed) | Q(email__iexact=typed)).first())
    
    if user:
        success = generate_new_token_and_send_reset_email(user, request)
        if not success:
            return "Error: something went wrong, please try again later"

    return False


@newrelic.agent.function_trace()
def generate_new_token_and_send_reset_email(user, request):

    reset_password = ResetPassword.objects.filter(user=user).first()

    if reset_password == None:
        reset_password = ResetPassword.objects.create_reset_password(user)

    user_date_counter = reset_password.date_reset_counter
    is_same_date = reset_password.date.date() == timezone.now().date()
    
    if is_same_date and user_date_counter >= 3:
        return False

    reset_password.date = timezone.now()
    reset_password.expire_date = timezone.now() + timezone.timedelta(minutes=15)
    reset_password.token = f'{token_urlsafe()}{token_urlsafe()}'

    if is_same_date:
        reset_password.date_reset_counter = user_date_counter + 1
    else:
        reset_password.date_reset_counter = 1
    
    reset_password.save()
    
    return send_reset_password_email(user.email, user.username, reset_password.token, request)


@newrelic.agent.function_trace()
def send_reset_password_email(email, username, token, request):
    api_key = os.environ['MJ_APIKEY_PUBLIC']
    api_secret = os.environ['MJ_APIKEY_PRIVATE']

    domain = os.environ['DOMAIN']

    # Email details
    sender_email = f'no-reply@{domain}'
    sender_name = 'Numble'

    recipient_email = email
    recipient_name = username

    # Mailjet template ID
    template_id = int(os.environ['MJ_TEMPLATE_ID'])

    # Variables to pass to the template
    variables = {
        'url': f'https://{domain}{reverse("play:password_reset_submit_view")}?token={token}',
        'username': username
    }

    # API endpoint for sending email
    url = 'https://api.mailjet.com/v3.1/send'

    # Email payload
    payload = {
        'Messages': [
            {
                'From': {
                    'Email': sender_email,
                    'Name': sender_name
                },
                'To': [
                    {
                        'Email': recipient_email,
                        'Name': recipient_name
                    }
                ],
                'TemplateID': template_id,
                'TemplateLanguage': True,
                'Variables': variables
            }
        ]
    }

    # Send the request
    response = requests.post(
        url,
        auth=(api_key, api_secret),
        headers={'Content-Type': 'application/json'},
        data=json.dumps(payload)
    )

    sent = response.status_code == 200
    log_event(request, f'password reset email for {username}: {"sent" if sent else "failed"}, {response.status_code}',
              'password_reset_requested', sent=sent, player=username)
    return sent


@newrelic.agent.function_trace()
def password_reset_submit_view(request):

    token = request.GET.get("token", False)

    if token:
        valid_token = ResetPassword.objects.filter(token=token).first()
    else: 
        return HttpResponseForbidden()
    
    if valid_token == None:
        return HttpResponseForbidden()
    
    if valid_token.expire_date <= timezone.now():
        return HttpResponseForbidden()
    
    template_name = 'play/password-reset/password-reset-submitted.html'

    return render(
        request,
        template_name,
        {
            "username": valid_token.user.username,
            "token": token,
        }
    )


@require_http_methods(["POST"])
@newrelic.agent.function_trace()
def password_reset_done_view(request):

    token = request.GET.get("token", False)
    password = request.POST.get("password", False)
    password2 = request.POST.get("password2", False)

    if not token:  
        return HttpResponseForbidden()
    
    if not password:
        return HttpResponseBadRequest()
    
    if token:
        valid_token = ResetPassword.objects.filter(token=token).first()
    else:
        return HttpResponseForbidden()

    if valid_token == None:
        return HttpResponseForbidden()

    if valid_token.expire_date <= timezone.now():
        return HttpResponseForbidden()

    template_name = 'play/password-reset/password-reset-submitted.html'

    error = False

    if len(password) < 8:
        error = True
        error_message = "Password is less than 8 characters long"
        
    if password != password2:
        error = True
        error_message = "The 2 entered passwords don't match"

    if error:
        return render(
            request,
            template_name,
            {
                "username": valid_token.user.username,
                "token": token,
                "error_message": error_message,
            }
        )
    else:
        valid_token.user.set_password(password)
        valid_token.user.save()

        # one-time use: expire the reset link as soon as it has been used
        valid_token.expire_date = timezone.now()
        valid_token.save()

        login(request, valid_token.user)
        return HttpResponseRedirect(reverse(base_reverse))
