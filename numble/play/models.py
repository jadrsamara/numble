from typing import Any
from django.conf import settings
from django.db import models
from django.utils import timezone
from secrets import token_urlsafe
import newrelic.agent


GAME_MODES = {
    "easy": "Easy Game Mode",
    "medium": "Medium Game Mode",
    "hard": "Hard Game Mode",
    "daily": "Daily Numble",
    "blind": "Blind Game Mode",
    "2d": "2 Dimensional Game Mode",
    "past": "Past Daily",  # a past day's daily, replayed for fun
}


class GameManager(models.Manager):

    @newrelic.agent.function_trace()
    def create_game(self, user, game_mode, number, expire_duration):
        game = self.create(
            user = user,
            game_mode = game_mode,
            number = number,
            date = timezone.now().date(),
            start_time = timezone.now(),
            expire_time = timezone.now() + timezone.timedelta(minutes=expire_duration),
            expire_date = (timezone.now() + timezone.timedelta(minutes=expire_duration)).date(),
        )
        return game
    
    @newrelic.agent.function_trace()
    def create_2d_game(self, user, game_mode, number, number2, pivot, expire_duration):
        game = self.create(
            user = user,
            game_mode = game_mode,
            number = number,
            number2 = number2,
            pivot = pivot,
            date = timezone.now().date(),
            start_time = timezone.now(),
            expire_time = timezone.now() + timezone.timedelta(minutes=expire_duration),
            expire_date = (timezone.now() + timezone.timedelta(minutes=expire_duration)).date(),
        )
        return game


class Game(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    date = models.DateField()
    start_time = models.TimeField()
    finish_time = models.TimeField(null=True)
    duration = models.DurationField(null=True)
    expire_time = models.TimeField()
    expire_date = models.DateField()
    number_of_tries = models.IntegerField(default=0)
    game_mode = models.CharField(max_length=6, choices=GAME_MODES)
    game_completed = models.BooleanField(default=False)
    number = models.CharField(max_length=10)
    number2 = models.CharField(max_length=10, null=True)
    pivot = models.IntegerField(null=True)
    tries = models.JSONField(default=dict)
    tries2 = models.JSONField(default=dict, null=True)
    game_won = models.BooleanField(default=False)
    lose_reason = models.CharField(blank=True, null=True, max_length=256)

    objects = GameManager()

    @newrelic.agent.function_trace()
    def save(self, *args, **kwargs):
        # Trace the save method (INSERT/UPDATE in the DB)
        super().save(*args, **kwargs)

    @newrelic.agent.function_trace()
    def delete(self, *args, **kwargs):
        # Trace the delete method (DELETE in the DB)
        super().delete(*args, **kwargs)


class LeaderboardManager(models.Manager):

    @newrelic.agent.function_trace()
    def create_leaderboard_item(self, game, user, game_mode, rank):
        leaderboard_item = self.create(
            user = user,
            game_mode = game_mode,
            rank = rank,
            date = timezone.now().date(),
            game = game
        )
        return leaderboard_item


class Leaderboard(models.Model):
    rank = models.IntegerField()
    game_mode = models.CharField(max_length=6, choices=GAME_MODES)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    game = models.ForeignKey(
        Game,
        on_delete=models.CASCADE,
    )
    date = models.DateField()

    objects = LeaderboardManager()

    @newrelic.agent.function_trace()
    def save(self, *args, **kwargs):
        # Trace the save method (INSERT/UPDATE in the DB)
        super().save(*args, **kwargs)

    @newrelic.agent.function_trace()
    def delete(self, *args, **kwargs):
        # Trace the delete method (DELETE in the DB)
        super().delete(*args, **kwargs)


class StreakManager(models.Manager):

    @newrelic.agent.function_trace()
    def create_streak(self, user):
        streak = self.create(
            user = user,
            streak = 1,
            date = (timezone.now() + timezone.timedelta(days=1)).date(),
        )
        return streak


class Streak(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    date = models.DateField()
    streak = models.IntegerField(default=0)

    objects = StreakManager()

    @newrelic.agent.function_trace()
    def save(self, *args, **kwargs):
        # Trace the save method (INSERT/UPDATE in the DB)
        super().save(*args, **kwargs)

    @newrelic.agent.function_trace()
    def delete(self, *args, **kwargs):
        # Trace the delete method (DELETE in the DB)
        super().delete(*args, **kwargs)


class Achievement(models.Model):
    """A badge a player has earned; what the codes and tiers mean is in achievements.py."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    code = models.CharField(max_length=30)
    tier = models.CharField(max_length=10)
    game = models.ForeignKey(Game, on_delete=models.SET_NULL, null=True)  # the game that earned it
    earned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "code", "tier"], name="one_badge_per_tier")]


class Avatar(models.Model):
    """A player's avatar: the chosen part per slot; the parts are in avatars.py."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="avatar")
    parts = models.JSONField(default=dict)


class Look(models.Model):
    """An avatar saved for later; only its player sees it. How many fit is in avatars.py."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="looks")
    parts = models.JSONField(default=dict)


class Follow(models.Model):
    """`follower` follows `following`; two players who follow each other are friends."""
    follower = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="following_set")
    following = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="follower_set")
    created_at = models.DateTimeField(auto_now_add=True)
    seen = models.BooleanField(default=False)  # has `following` seen this new follower yet

    class Meta:
        constraints = [models.UniqueConstraint(fields=["follower", "following"], name="follow_once")]


class Challenge(models.Model):
    """`game` replays `original`'s puzzle through a challenge link. Just for fun: it counts for nothing."""
    original = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="challenges")
    game = models.OneToOneField(Game, on_delete=models.CASCADE, related_name="challenge")


class PastDaily(models.Model):
    """`game` replays the daily of `day` (mode "past"). Just for fun: it counts for nothing."""
    game = models.OneToOneField(Game, on_delete=models.CASCADE, related_name="past_daily")
    day = models.DateField()


class Reaction(models.Model):
    """`user`'s emoji on a feed item (a finished game or an earned badge): one each, from EMOJIS."""
    EMOJIS = ["👏", "🔥", "🤯", "😂", "❤️"]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    game = models.ForeignKey(Game, on_delete=models.CASCADE, null=True)
    achievement = models.ForeignKey(Achievement, on_delete=models.CASCADE, null=True)
    emoji = models.CharField(max_length=8, default="👏")
    seen = models.BooleanField(default=False)  # has the item's player seen it yet

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "game"], condition=models.Q(game__isnull=False), name="clap_game_once"),
            models.UniqueConstraint(fields=["user", "achievement"], condition=models.Q(achievement__isnull=False), name="clap_badge_once"),
        ]


def counted_games():
    """Games that count for streaks, leaderboards, badges and stats: not past dailies or challenges."""
    return Game.objects.exclude(game_mode="past").filter(challenge__isnull=True)


def new_reactions(user):
    """Reactions on `user`'s games and badges that they haven't seen in the feed yet."""
    return Reaction.objects.filter(models.Q(game__user=user) | models.Q(achievement__user=user), seen=False).exclude(user=user)


def friend_ids(user):
    """Ids of the players `user` follows who follow back."""
    following = Follow.objects.filter(follower=user).values_list("following_id", flat=True)
    return set(Follow.objects.filter(following=user, follower_id__in=following).values_list("follower_id", flat=True))


def current_streak(user):
    """A streak's date is the day it must be extended by; once that day has passed it is 0."""
    streak = Streak.objects.filter(user=user).first()
    return streak.streak if streak and streak.date >= timezone.now().date() else 0


def dailies_won(user):
    return Game.objects.filter(user=user, game_mode='daily', game_won=True).count()


# --- The owner's stats page: written by tracking.py, read by owner_stats.py ---
# `who` is "u<user id>" for a member, "g<browser id>" for someone without an account

class ActivityDay(models.Model):
    """`who` had the site open on `day` (UTC)."""
    who = models.CharField(max_length=40)
    day = models.DateField()
    first_seen = models.DateTimeField()
    last_seen = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["day", "who"], name="one_activity_per_day")]


class UserAction(models.Model):
    """How many times `who` did `action` on `day`. Members' games are not here: they are in Game."""
    who = models.CharField(max_length=40)
    day = models.DateField()
    action = models.CharField(max_length=30)
    count = models.IntegerField(default=1)
    last_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["who", "day", "action"], name="one_action_per_day")]


class SignupSource(models.Model):
    """Where `who` first came from. Blank = not known (they came before this was saved)."""
    who = models.CharField(max_length=40, unique=True)
    source = models.CharField(max_length=80, blank=True)
    page = models.CharField(max_length=40, blank=True)
    country = models.CharField(max_length=2, blank=True)
    device = models.CharField(max_length=10, blank=True)
    last_screen = models.CharField(max_length=40, blank=True)  # the last page before their first game


class TrafficCount(models.Model):
    """Visits per day, as four separate totals (`kind`: country, source, page, device), linked to nobody.
    Audience "visitor" and "user" passed the browser check; "all" counts everyone, bots too."""
    day = models.DateField()
    audience = models.CharField(max_length=10)
    kind = models.CharField(max_length=10)
    value = models.CharField(max_length=80)
    visits = models.IntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["day", "audience", "kind", "value"], name="one_traffic_total")]


class ResetPasswordManager(models.Manager):

    @newrelic.agent.function_trace()
    def create_reset_password(self, user):
        reset_password = self.create(
            user = user,
            date_reset_counter = 0,
            date = timezone.now(),
            expire_date = timezone.now() + timezone.timedelta(minutes=15),
            token = f'{token_urlsafe()}{token_urlsafe()}'
        )
        return reset_password


class ResetPassword(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    date = models.DateTimeField()
    expire_date = models.DateTimeField()
    date_reset_counter = models.IntegerField(default=0)
    token = models.CharField(max_length=100)

    objects = ResetPasswordManager()

    @newrelic.agent.function_trace()
    def save(self, *args, **kwargs):
        # Trace the save method (INSERT/UPDATE in the DB)
        super().save(*args, **kwargs)

    @newrelic.agent.function_trace()
    def delete(self, *args, **kwargs):
        # Trace the delete method (DELETE in the DB)
        super().delete(*args, **kwargs)