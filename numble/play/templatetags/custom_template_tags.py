import datetime
from django import template
import newrelic.agent

from .. models import Challenge, Follow, Game, current_streak, dailies_won
from .. import avatars, badge_art

register = template.Library()


@register.simple_tag
@newrelic.agent.function_trace()
def get_value_2d(l, i, j):
    try:
        return l[i][j]
    except:
        return None
    

@register.simple_tag
@newrelic.agent.function_trace()
def get_blind(game, i):
    try:
        correct = 0
        partial = 0
        for i, try_number in enumerate(game.tries[f"try{i+1}"]):
            if try_number == game.number[i]:
                correct += 1
            elif try_number in game.number:
                partial += 1
        return {
            "correct": correct,
            "partial": partial,
        }
    except:
        return {
            "correct": 0,
            "partial": 0,
        }
    

@register.simple_tag
@newrelic.agent.function_trace()
def get_color(game, i, j):
    try:
        i += 1
        if game.tries[f"try{i}"][j] == game.number[j]:
            return 'green'
        elif game.tries[f"try{i}"][j] in game.number:
            return 'orange'
        return 'gray'
    except:
        return None
    

@register.simple_tag
@newrelic.agent.function_trace()
def get_color_by_number(number, try_number, j):
    try:
        if number[j] == try_number[j]:
            return 'green'
        elif try_number[j] in number:
            return 'orange'
        return 'gray'
    except:
        return None
    

@register.simple_tag
@newrelic.agent.function_trace()
def get_color_by_numbers(number, number2, try_number, j):
    try:
        if number[j] == try_number[j] or number2[j] == try_number[j]:
            return 'green'
        elif try_number[j] in number or try_number[j] in number2:
            return 'orange'
        return 'gray'
    except:
        return None
    
    
@register.simple_tag
@newrelic.agent.function_trace()
def get_2d_color(game, i, j):
    try:
        i += 1
        if game.tries2[f"try{i}"][j] == game.number2[j]:
            return 'green'
        elif game.tries2[f"try{i}"][j] in game.number2:
            return 'orange'
        return 'gray'
    except:
        return None
    

@register.simple_tag
@newrelic.agent.function_trace()
def get_value_1d(l, i):
    try:
        return l[i]
    except:
        return None
    
    
@register.simple_tag
@newrelic.agent.function_trace()
def increment(i):
    return i+1
    

@register.simple_tag
@newrelic.agent.function_trace()
def get_theme(request):
    try:
        mode = request.COOKIES.get('dark_mode')  # Returns None if the cookie is not set
        if mode == None:
            return 'light'
        else:
            return mode
    except:
        return 'light'
    

@register.simple_tag
@newrelic.agent.function_trace()
def get_user_stats(user):
    return {
        "dailies": dailies_won(user),
        "streak": current_streak(user),
    }


@register.simple_tag
@newrelic.agent.function_trace()
def get_user_streaks(games, game_mode):

    users_dict = dict()
    users_wl_raation_dict = dict()

    for game in games:
        users_dict.update({game.user.pk: 0})

    for user in users_dict:

        users_dict[user] = dailies_won(user) if game_mode == 'daily' else current_streak(user)

        total_games = Game.objects.filter(user=user, game_completed=True).count()
        total_games_won = Game.objects.filter(user=user, game_completed=True, game_won=True).count()
        users_wl_raation_dict[user] = f'{(total_games_won/total_games)*100:.2f}'.rstrip('0').rstrip('.')
    
    return (users_dict, users_wl_raation_dict)


@register.simple_tag
@newrelic.agent.function_trace()
def get_user_streak(user, user_streaks):
    return user_streaks[0][user.pk]


@register.simple_tag
@newrelic.agent.function_trace()
def get_user_wl_ratio(user, user_streaks):
    return user_streaks[1][user.pk]


@newrelic.agent.function_trace()
def pretty_time_delta(seconds):
    seconds = int(seconds)
    days, seconds = divmod(seconds, 86400)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    if days > 0:
        return '%dd %dh %dm %ds' % (days, hours, minutes, seconds)
    elif hours > 0:
        return '%dh %d m %ds' % (hours, minutes, seconds)
    elif minutes > 0:
        return '%dm %ds' % (minutes, seconds)
    else:
        return '%ds' % (seconds,)


@register.filter
@newrelic.agent.function_trace()
def convert_to_readable_time(time):    
    return pretty_time_delta(time.total_seconds())


@register.simple_tag
def share_text(game):
    """What the Share button copies: one emoji row per try, like Wordle (blind mode: the counts)."""
    from ..views import GAME_TRIES_LIMIT

    def row(number, guess):
        return ''.join('🟩' if g == n else '🟧' if g in number else '⬜' for g, n in zip(guess, number))

    lines = []
    for i in range(1, game.number_of_tries + 1):
        guess = game.tries[f"try{i}"]
        if game.game_mode == 'blind':
            correct = sum(g == n for g, n in zip(guess, game.number))
            lines.append(f"🟩 {correct}  🟧 {sum(g in game.number for g in guess) - correct}")
        elif game.game_mode == '2d':
            lines.append(row(game.number, guess) + '  ' + row(game.number2, game.tries2[f"try{i}"]))
        else:
            lines.append(row(game.number, guess))
    score = game.number_of_tries if game.game_won else 'X'
    day = f" {game.date:%b} {game.date.day}" if game.game_mode == 'daily' else ''
    head = f"Numble {game.game_mode}{day} {score}/{GAME_TRIES_LIMIT[game.game_mode]} ⏲️ {convert_to_readable_time(game.duration)}"
    return '\n'.join([head, *lines, 'https://numble.one'])


@register.simple_tag
def challenge_board(game):
    """Everyone who played this puzzle through a challenge link, best first; empty if nobody did."""
    challenge = Challenge.objects.filter(game=game).select_related("original__user__avatar").first()
    original = challenge.original if challenge else game
    games = [original] + [c.game for c in original.challenges.select_related("game__user__avatar")]
    if len(games) == 1:
        return []
    return sorted(games, key=lambda g: (not g.game_won, not g.game_completed, g.number_of_tries,
                                        g.duration or datetime.timedelta.max))


@register.simple_tag
def avatar(user, size=24, fallback=""):
    return avatars.of(user, size, fallback)


@register.simple_tag
def badge_svg(code, tier, size=56, locked=False):
    return badge_art.svg(code, tier, size, locked)


@register.simple_tag
def new_followers(user):
    return Follow.objects.filter(following=user, seen=False).count()
