"""
Achievements: badges earned from a player's games, in five tiers.

A badge is earned by the game that first pushes a count past its threshold, so replaying a
player's history credits past games too. Earned badges are saved when a game finishes; the
profile shows saved and replayed badges together, so nobody waits for a game to see old ones.
"""
import calendar
import datetime
import logging
from collections import Counter, defaultdict

from django.db import transaction
from django.utils import timezone

from . import events
from .models import Achievement, Follow, Leaderboard, counted_games

TIERS = ["bronze", "silver", "gold", "legendary", "mythic"]
MODES = ["easy", "medium", "hard", "daily", "blind", "2d"]

# code, name, what is counted, thresholds for bronze/silver/gold/legendary/mythic (None: no badge in that tier)
# Listed hardest first: within a tier, the profile shows badges in this order.
FAMILIES = [
    ("flawless", "Flawless", "hard wins in 4 tries or fewer and under a minute", [None, 5, 25, 100, 250]),
    ("lucky", "Lucky Guess", "win on the very first try", [None, None, 1, None, None]),
    ("lightning", "Lightning", "wins in under 30 seconds", [25, 100, 500, 1500, 5000]),
    ("hard_fast", "Hard & Fast", "hard wins in under 90 seconds", [5, 25, 100, 300, 1000]),
    ("sharpshooter", "Sharpshooter", "wins in 3 tries or fewer", [10, 50, 200, 500, 1500]),
    ("hard_precision", "Mastermind", "hard wins in 4 tries or fewer", [5, 25, 100, 300, 1000]),
    ("blind_instinct", "Echolocation", "blind wins in 6 tries or fewer", [5, 50, 200, 500, 1500]),
    ("vision_2d", "Navigator", "2D wins in 4 tries or fewer", [3, 15, 50, 150, 500]),
    ("unbeaten", "Unbeaten", "wins in a row without a loss", [25, 100, 250, 500, 1000]),
    ("podium", "Podium", "best leaderboard rank", [10, 3, 1, None, None]),
    ("reign", "Reigning Champion", "days at #1 on a leaderboard", [7, 30, 100, 365, 1000]),
    ("collector", "Board Collector", "modes with you on the leaderboard at once", [None, 2, 4, 6, None]),
    ("perfect_month", "Perfect Month", "calendar months with every daily won", [None, None, 1, 3, 12]),
    ("popular", "Popular", "followers", [3, 10, 25, 50, 100]),
    ("on_fire", "On Fire", "days in a row with a win", [3, 7, 30, 100, 365]),
    ("daily_run", "Daily Ritual", "days in a row winning the daily", [3, 7, 30, 100, 365]),
    ("dailies", "Daily Devotee", "dailies won", [7, 30, 100, 365, 1000]),
    ("all_rounder", "All-Rounder", "wins in every mode", [1, 10, 50, 200, 500]),
    ("hard_wins", "Hard Worker", "hard wins", [10, 50, 200, 500, 1500]),
    ("blind_wins", "Blindfolded", "blind wins", [10, 50, 250, 750, 2000]),
    ("wins_2d", "Second Dimension", "2D wins", [10, 50, 150, 500, 1500]),
    ("medium_wins", "Middle Ground", "medium wins", [10, 50, 200, 500, 1500]),
    ("marathon", "Marathon", "wins in one day", [25, 50, 100, 200, 300]),
    ("quick", "Quick Thinker", "wins in under a minute", [10, 100, 500, 1500, 5000]),
    ("wins", "Winner", "wins", [1, 100, 500, 2000, 5000]),
    ("veteran", "Veteran", "games played", [50, 250, 1000, 5000, 10000]),
    ("regular", "Regular", "days played", [7, 30, 100, 365, 1000]),
]
FAMILY = {f[0]: f for f in FAMILIES}
# a line about each achievement for its own page
ABOUT = {
    "flawless": "Win hard mode in 4 tries or fewer and in under a minute: speed and precision on the toughest board.",
    "lucky": "Guess the number on your very first try. Pure luck, and it only has to happen once.",
    "lightning": "Win any game in under 30 seconds. Think fast, type faster.",
    "hard_fast": "Win hard mode in under 90 seconds.",
    "sharpshooter": "Win any game in 3 tries or fewer.",
    "hard_precision": "Win hard mode in 4 tries or fewer: crack the hardest numbers with almost no guesses.",
    "blind_instinct": "Win blind mode in 6 tries or fewer, working from feel alone.",
    "vision_2d": "Win 2D mode in 4 tries or fewer.",
    "unbeaten": "Win games one after another without a single loss. One loss starts the count again.",
    "podium": "Climb any leaderboard: into the top 10, the top 3, then all the way to #1.",
    "reign": "Hold #1 on a leaderboard. Every day you stay on top counts, on every board you lead.",
    "collector": "Be on the leaderboards of several modes at the same time.",
    "perfect_month": "Win the daily on every single day of a calendar month.",
    "popular": "Get other players to follow you.",
    "on_fire": "Win at least one game every day, day after day. Miss a day and the run starts again.",
    "daily_run": "Win the daily puzzle day after day without missing one.",
    "dailies": "Win daily puzzles. Every one counts, in a row or not.",
    "all_rounder": "Win in every mode. This counts your wins in the mode you've won least.",
    "hard_wins": "Win games in hard mode.",
    "blind_wins": "Win games in blind mode.",
    "wins_2d": "Win games in 2D mode.",
    "medium_wins": "Win games in medium mode.",
    "marathon": "Win lots of games in a single day.",
    "quick": "Win any game in under a minute.",
    "wins": "Win games, in any mode.",
    "veteran": "Play games, win or lose.",
    "regular": "Play on different days. Every day you play at least one game counts.",
}
LOWER_IS_BETTER = {"podium"}

logger = logging.getLogger("django")


def replay(games):
    """Yield (game, stats) after each game, oldest first. Each stat is the best value reached so far."""
    s = Counter()
    days, day_wins, mode_wins, month_dailies = set(), Counter(), Counter(), Counter()
    unbeaten = win_days = daily_days = 0
    last_win_day = last_daily_day = None
    one_day = datetime.timedelta(days=1)

    for g in games:
        seconds = g.duration.total_seconds() if g.duration else None
        s["veteran"] += 1
        days.add(g.date)
        s["regular"] = len(days)
        if not g.game_won:
            unbeaten = 0
            yield g, s
            continue

        unbeaten += 1
        s["unbeaten"] = max(s["unbeaten"], unbeaten)
        s["wins"] += 1
        mode_wins[g.game_mode] += 1
        s["all_rounder"] = min(mode_wins[m] for m in MODES)
        day_wins[g.date] += 1
        s["marathon"] = max(s["marathon"], day_wins[g.date])

        if last_win_day != g.date:
            win_days = win_days + 1 if last_win_day == g.date - one_day else 1
            last_win_day = g.date
        s["on_fire"] = max(s["on_fire"], win_days)

        if g.game_mode == "daily":
            s["dailies"] += 1
            if last_daily_day != g.date:
                daily_days = daily_days + 1 if last_daily_day == g.date - one_day else 1
                last_daily_day = g.date
                month = (g.date.year, g.date.month)
                month_dailies[month] += 1
                s["perfect_month"] += month_dailies[month] == calendar.monthrange(*month)[1]
            s["daily_run"] = max(s["daily_run"], daily_days)

        tries, mode = g.number_of_tries, g.game_mode
        s["hard_wins"] += mode == "hard"
        s["blind_wins"] += mode == "blind"
        s["wins_2d"] += mode == "2d"
        s["medium_wins"] += mode == "medium"
        s["lucky"] += tries == 1
        s["sharpshooter"] += tries <= 3
        s["hard_precision"] += mode == "hard" and tries <= 4
        s["blind_instinct"] += mode == "blind" and tries <= 6
        s["vision_2d"] += mode == "2d" and tries <= 4
        if seconds is not None:
            s["quick"] += seconds < 60
            s["lightning"] += seconds < 30
            s["hard_fast"] += mode == "hard" and seconds < 90
            s["flawless"] += mode == "hard" and tries <= 4 and seconds < 60
        yield g, s


def reached(code, value, threshold):
    if code in LOWER_IS_BETTER:
        return value is not None and value <= threshold
    return value >= threshold


def evaluate(user):
    """Return ({(code, tier): game_id}, stats) for everything the player has earned so far."""
    found = {}

    def credit(code, value, game_id):
        for tier, threshold in zip(TIERS, FAMILY[code][3]):
            if threshold is not None and (code, tier) not in found and reached(code, value, threshold):
                found[(code, tier)] = game_id

    stats = Counter()
    games = counted_games().filter(user=user, game_completed=True).order_by("pk").only(
        "pk", "date", "game_mode", "game_won", "number_of_tries", "duration")
    for game, stats in replay(games):
        for code in stats:
            credit(code, stats[code], game.pk)

    board = list(Leaderboard.objects.filter(user=user).order_by("rank"))
    stats["podium"] = board[0].rank if board else None
    stats["collector"] = len({row.game_mode for row in board})
    for row in board:
        credit("podium", row.rank, row.game_id)
    if board:
        credit("collector", stats["collector"], max(row.game_id for row in board))

    stats["popular"] = Follow.objects.filter(following=user).count()
    credit("popular", stats["popular"], None)
    stats["reign"] = len(reign_days()[user.pk])
    credit("reign", stats["reign"], None)

    for code, tier, game_id in Achievement.objects.filter(user=user).values_list("code", "tier", "game_id"):
        found.setdefault((code, tier), game_id)  # once earned, a badge stays even if the rank is lost
        if code.startswith("ev_"):
            found.setdefault((code, "any"), game_id)  # an event badge from any year unlocks its avatar item
    return found, stats


def reign_days():
    """The days each player ended at #1, in order, once per board, from game history: #1 is the best win so far
    (fewest tries, then fastest; a tie keeps the earlier one), as on the leaderboard."""
    games = (counted_games().filter(game_won=True, game_completed=True).exclude(user__username="Anonymous")
             .order_by("date", "pk").values_list("game_mode", "date", "number_of_tries", "duration", "user_id"))
    days, best = defaultdict(list), {}  # best: mode -> ((tries, duration), holder, since)

    def held(user_id, since, until):
        days[user_id] += [since + datetime.timedelta(days=n) for n in range((until - since).days)]

    for mode, date, tries, duration, user_id in games:
        if duration is not None and (mode not in best or (tries, duration) < best[mode][0]):
            if mode in best:
                held(*best[mode][1:], date)
            best[mode] = ((tries, duration), user_id, date)
    for _, user_id, since in best.values():
        held(user_id, since, timezone.localdate())
    for dates in days.values():
        dates.sort()
    return days


def earned_while_away(user, code, tier):
    """When the player earned a badge that comes without playing: followers, or days at #1 (a day counts once it is over).
    None for every other badge: those are earned, and saved, when a game finishes."""
    if code not in ("popular", "reign"):
        return None
    last = FAMILY[code][3][TIERS.index(tier)] - 1  # the follower or day that completed it
    if code == "popular":
        return Follow.objects.filter(following=user).order_by("created_at")[last].created_at
    day = reign_days()[user.pk][last] + datetime.timedelta(days=1)
    return datetime.datetime.combine(day, datetime.time(), tzinfo=datetime.timezone.utc)


def award(user, game):
    """Save newly earned badges after `game` finished; return the ones this game earned.
    Never lets an achievements problem affect the game itself."""
    try:
        with transaction.atomic():
            found, _ = evaluate(user)
            saved = set(Achievement.objects.filter(user=user).values_list("code", "tier"))
            new = [key for key in found if key not in saved and key[1] != "any"]
            Achievement.objects.bulk_create(
                [Achievement(user=user, code=code, tier=tier, game_id=found[(code, tier)]) for code, tier in new],
                ignore_conflicts=True)
            for code, tier in new:
                if when := earned_while_away(user, code, tier):
                    Achievement.objects.filter(user=user, code=code, tier=tier).update(earned_at=when)
            new = badges([key for key in new if found[key] == game.pk], best_only=False)
    except Exception:
        logger.exception("achievements: award failed")
        new = []
    return new + events.award(user, game)


def badge(code, tier):
    if code.startswith("ev_"):
        return events.badge(code, tier)
    _, name, what, thresholds = FAMILY[code]
    threshold = thresholds[TIERS.index(tier)]
    text = what if code == "lucky" else f"{what}: {threshold}"
    if code == "podium":
        text = "reached #1 on a leaderboard" if threshold == 1 else f"reached the top {threshold} of a leaderboard"
    return {"code": code, "tier": tier, "name": name, "text": text}


def badges(keys, best_only=True):
    """Badges sorted hardest first: by tier, then by family. best_only keeps each family's top tier."""
    order = {f[0]: i for i, f in enumerate(FAMILIES)}
    keys = sorted((k for k in keys if k[1] != "any"), key=lambda k: (  # event badges (tier = year) rank just above gold
        -TIERS.index(k[1]) if k[1] in TIERS else -2.5, order.get(k[0], len(order)), -int(k[1]) if k[1].isdigit() else 0))
    if best_only:
        seen = set()
        keys = [k for k in keys if not (k[0] in seen or seen.add(k[0]))]
    return [badge(code, tier) for code, tier in keys]


def detail(code, found, stats):
    """One achievement tier by tier: what each tier needs, whether it's earned, and how far along the player is."""
    _, name, what, thresholds = FAMILY[code]
    value = stats.get(code) or 0
    lower = code in LOWER_IS_BETTER
    tiers = []
    for tier, goal in zip(TIERS, thresholds):
        if goal is not None:
            earned = (code, tier) in found
            percent = 100 if earned else (None if lower else min(99, 100 * value // goal))
            tiers.append({**badge(code, tier), "earned": earned, "goal": f"#{goal}" if lower else goal, "percent": percent})
    best = [t["tier"] for t in tiers if t["earned"]]
    return {"code": code, "name": name, "what": what, "about": ABOUT[code], "tiers": tiers,
            "value": (f"#{value}" if value else "unranked") if lower else value,
            "tier": best[-1] if best else None, "shown_tier": best[-1] if best else tiers[0]["tier"]}


def progress(found, stats):
    """Every family: the best tier earned and the next goal; earned ones first, hardest first."""
    rows = []
    for code, name, what, thresholds in FAMILIES:
        tiers = [(tier, t) for tier, t in zip(TIERS, thresholds) if t is not None]
        earned = [tier for tier, _ in tiers if (code, tier) in found]
        upcoming = [(tier, t) for tier, t in tiers if (code, tier) not in found]
        value = stats.get(code) or 0
        row = {"code": code, "name": name, "what": what, "tier": earned[-1] if earned else None,
               "shown_tier": earned[-1] if earned else tiers[0][0], "next_tier": None}
        if upcoming:
            next_tier, goal = upcoming[0]
            lower = code in LOWER_IS_BETTER
            row.update(next_tier=next_tier, value=f"#{value}" if lower and value else ("-" if lower else value),
                       next=f"#{goal}" if lower else goal, percent=None if lower else min(100, 100 * value // goal))
        rows.append(row)
    rows.sort(key=lambda r: -TIERS.index(r["tier"]) if r["tier"] else 1)
    return rows
