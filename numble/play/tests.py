"""
Run from the numble/ folder that contains manage.py:
  Linux/macOS:  DJANGO_SETTINGS_MODULE=numble.test_settings python manage.py test
  PowerShell:   $env:DJANGO_SETTINGS_MODULE="numble.test_settings"; python manage.py test
"""
import datetime
import gzip
import time
import threading
import json
import logging
import random
import re
from contextlib import contextmanager
from unittest import mock

from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.db import connection
from django.http import Http404
from django.test import Client, RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from custom_log_handler import NewRelicLogHandler, redact_url
from . import achievements, avatars, badge_art, events, owner_stats, tracking
from .models import (Achievement, ActivityDay, Avatar, Challenge, Follow, Game, Leaderboard, Reaction, ResetPassword, SignupSource, Streak,
                     TrafficCount, UserAction, friend_ids)

PASSWORD = "S3cret-Pa55word!"
MODES = ["easy", "medium", "hard", "daily", "blind", "2d"]


# ---------- helpers ----------

def signup(client, username="player1", email=None, password=PASSWORD):
    return client.post("/signup/done/", {
        "username": username, "email": email or f"{username}@example.com",
        "password": password, "firstname": "First", "lastname": "Last",
    })


def logged_in_client(username="player1"):
    client = Client()
    signup(client, username)
    return client


def start_game(client, mode):
    response = client.get(f"/games/{mode}/")
    assert response.status_code == 302, response.status_code
    game_id = int(response["Location"].rstrip("/").split("/")[-1])
    return Game.objects.get(pk=game_id)


def wrong(number):
    """Same length as number, every digit wrong."""
    return "".join(str((int(d) + 1) % 10) for d in number)


def guess(client, game, digits, digits2=None):
    data = {f"input_cell{i}": d for i, d in enumerate(digits)}
    if game.game_mode == "2d":
        data.update({f"input_cell2_{i}": d for i, d in enumerate(digits2 or digits)})
    return client.post(f"/games/{game.game_mode}/{game.pk}/submit/", data)


def win(client, game):
    return guess(client, game, game.number, game.number2)


def original_daily_number(date):
    """The daily-number algorithm exactly as it was originally written."""
    random.seed(int(str(date).replace("-", "")))
    numbers = list(range(10))
    random.shuffle(numbers)
    return "".join(str(n) for n in numbers[:4])


# ---------- pages ----------

class PublicPagesTests(TestCase):
    def test_public_pages_load(self):
        for url in ["/", "/play/", "/leaderboard/", "/login/", "/signup/",
                    "/password_reset/", "/about/", "/health/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_leaderboard_every_mode_and_unknown_mode(self):
        for mode in MODES + ["nonsense"]:
            with self.subTest(mode=mode):
                self.assertEqual(self.client.get(f"/leaderboard/?game_mode={mode}").status_code, 200)

    def test_not_found(self):
        self.assertEqual(self.client.get("/games/nope/").status_code, 404)
        self.assertEqual(self.client.get("/user/nobody/").status_code, 404)
        self.assertEqual(self.client.get("/games/easy/999999/").status_code, 404)


# ---------- accounts ----------

class SignupTests(TestCase):
    def test_signup_logs_in(self):
        response = signup(self.client)
        self.assertEqual(response.status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)

    def test_signup_rejections(self):
        signup(self.client, "taken")
        self.client.logout()
        cases = [
            ({"username": "taken"}, b"already registered"),
            ({"username": "other", "email": "taken@example.com"}, b"already registered"),
            ({"username": "ab"}, b"invalid"),
            ({"username": "bad name!"}, b"invalid"),
            ({"username": "fine_name", "email": "not-an-email"}, b"invalid"),
            ({"username": "fine_name2", "password": "short"}, b"less than 8"),
            ({"username": "x" * 21}, b"character limit"),
        ]
        for overrides, message in cases:
            with self.subTest(overrides=overrides):
                data = {"username": "u", "email": "new@example.com", "password": PASSWORD,
                        "firstname": "", "lastname": ""}
                data.update(overrides)
                response = self.client.post("/signup/done/", data)
                self.assertEqual(response.status_code, 200)
                self.assertIn(message, response.content)


class LoginTests(TestCase):
    def setUp(self):
        signup(Client())

    def test_login_and_logout(self):
        response = self.client.post("/login/done/", {"username": "player1", "password": PASSWORD})
        self.assertEqual(response.status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)
        self.client.get("/logout/")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_wrong_password(self):
        response = self.client.post("/login/done/", {"username": "player1", "password": "nope"})
        self.assertIn(b"incorrect", response.content)

    def test_next_redirect_stays_on_site(self):
        cases = {
            "/play/": "/play/",
            "https://evil.example/phish": "/",
            "//evil.example/x": "/",
        }
        for target, expected in cases.items():
            with self.subTest(target=target):
                client = Client()
                response = client.post(f"/login/done/?next={target}", {"username": "player1", "password": PASSWORD})
                self.assertEqual(response["Location"], expected)

    def test_login_page_redirects_when_logged_in(self):
        self.client.post("/login/done/", {"username": "player1", "password": PASSWORD})
        response = self.client.get("/login/?next=/leaderboard/")
        self.assertEqual(response["Location"], "/leaderboard/")

    def test_session_lasts_long_and_is_renewed(self):
        self.client.post("/login/done/", {"username": "player1", "password": PASSWORD})
        session = Session.objects.get(pk=self.client.session.session_key)
        self.assertGreater(session.expire_date, timezone.now() + datetime.timedelta(days=390))
        # an old session that is about to expire gets a fresh 400 days on the next visit, and stays logged in
        data = session.get_decoded()
        data["renewed"] = "2000-01"
        session.session_data = Session.objects.encode(data)
        session.expire_date = timezone.now() + datetime.timedelta(days=1)
        session.save()
        self.client.get("/")
        self.assertGreater(Session.objects.get(pk=session.pk).expire_date, timezone.now() + datetime.timedelta(days=390))
        self.assertIn("_auth_user_id", self.client.session)


class ProfileTests(TestCase):
    def test_profile_pages(self):
        client = logged_in_client()
        win(client, start_game(client, "easy"))
        response = client.get("/user/player1/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "player1")
        self.assertEqual(Client().get("/user/player1/").status_code, 200)


class PasswordResetTests(TestCase):
    def setUp(self):
        signup(Client())
        patcher = mock.patch("play.views.requests.post")
        self.mailjet = patcher.start()
        self.mailjet.return_value.status_code = 200
        self.mailjet.return_value.json.return_value = {}
        self.addCleanup(patcher.stop)

    def request_reset(self):
        self.client.post("/password_reset/", {"email_or_username": "player1"})
        return ResetPassword.objects.get(user__username="player1").token

    def test_full_reset_flow(self):
        token = self.request_reset()
        payload = json.loads(self.mailjet.call_args.kwargs["data"])
        self.assertIn(token, payload["Messages"][0]["Variables"]["url"])
        self.assertEqual(self.client.get(f"/password_reset/submit/?token={token}").status_code, 200)

        response = self.client.post(f"/password_reset/done/?token={token}", {"password": "short", "password2": "short"})
        self.assertContains(response, "less than 8")
        response = self.client.post(f"/password_reset/done/?token={token}", {"password": "aaaaaaaa1", "password2": "bbbbbbbb1"})
        self.assertContains(response, "match")

        new = "N3w-Pa55word!!"
        response = self.client.post(f"/password_reset/done/?token={token}", {"password": new, "password2": new})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.get(username="player1").check_password(new))

        # single use
        response = Client().post(f"/password_reset/done/?token={token}", {"password": "x" * 10, "password2": "x" * 10})
        self.assertEqual(response.status_code, 403)

    def test_bad_tokens(self):
        self.assertEqual(self.client.get("/password_reset/submit/?token=bogus").status_code, 403)
        self.assertEqual(self.client.get("/password_reset/submit/").status_code, 403)
        response = self.client.post("/password_reset/done/?token=bogus", {"password": "x" * 10, "password2": "x" * 10})
        self.assertEqual(response.status_code, 403)

    def test_expired_token(self):
        token = self.request_reset()
        ResetPassword.objects.update(expire_date=timezone.now() - datetime.timedelta(minutes=1))
        self.assertEqual(self.client.get(f"/password_reset/submit/?token={token}").status_code, 403)

    def test_three_requests_per_day(self):
        for _ in range(4):
            self.client.post("/password_reset/", {"email_or_username": "player1"})
        self.assertEqual(self.mailjet.call_count, 3)

    def test_unknown_user_sends_nothing(self):
        self.client.post("/password_reset/", {"email_or_username": "nobody"})
        self.assertEqual(self.mailjet.call_count, 0)


# ---------- games ----------

class GameFlowTests(TestCase):
    def setUp(self):
        self.client = logged_in_client()

    def test_win_every_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                game = start_game(self.client, mode)
                self.assertEqual(self.client.get(f"/games/{mode}/{game.pk}/").status_code, 200)
                self.assertEqual(guess(self.client, game, wrong(game.number), wrong(game.number2 or game.number)).status_code, 200)
                self.assertEqual(win(self.client, game).status_code, 200)
                game.refresh_from_db()
                self.assertTrue(game.game_completed and game.game_won)
                self.assertEqual(game.number_of_tries, 2)
                self.assertTrue(Leaderboard.objects.filter(game=game).exists())
                self.assertEqual(self.client.get(f"/games/{mode}/{game.pk}/").status_code, 200)

    def test_forfeit_every_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                if mode == "daily":
                    continue  # one daily per day; covered below
                game = start_game(self.client, mode)
                self.assertEqual(self.client.post(f"/games/{mode}/{game.pk}/forfeit/").status_code, 200)
                game.refresh_from_db()
                self.assertTrue(game.game_completed)
                self.assertFalse(game.game_won)
                self.assertEqual(game.lose_reason, "Game forfeited")

    def test_lose_by_running_out_of_tries(self):
        limits = {"easy": 7, "blind": 12, "2d": 7}
        for mode, limit in limits.items():
            with self.subTest(mode=mode):
                game = start_game(self.client, mode)
                for _ in range(limit):
                    guess(self.client, game, wrong(game.number), wrong(game.number2 or game.number))
                game.refresh_from_db()
                self.assertTrue(game.game_completed)
                self.assertFalse(game.game_won)
                self.assertEqual(game.lose_reason, "No more tries left")
                self.assertEqual(game.number_of_tries, limit)

    def test_unfinished_game_is_resumed(self):
        game = start_game(self.client, "easy")
        self.assertEqual(start_game(self.client, "easy").pk, game.pk)

    def test_daily_once_per_day_when_logged_in(self):
        game = start_game(self.client, "daily")
        win(self.client, game)
        self.assertEqual(start_game(self.client, "daily").pk, game.pk)

    def test_completed_game_ignores_more_guesses(self):
        game = start_game(self.client, "easy")
        win(self.client, game)
        guess(self.client, game, wrong(game.number))
        game.refresh_from_db()
        self.assertEqual(game.number_of_tries, 1)

    def test_other_player_cannot_play_my_game(self):
        game = start_game(self.client, "easy")
        other = logged_in_client("player2")
        self.assertEqual(guess(other, game, game.number).status_code, 404)
        self.assertEqual(other.post(f"/games/easy/{game.pk}/forfeit/").status_code, 404)

    def test_timeout(self):
        game = start_game(self.client, "easy")
        past = timezone.now() - datetime.timedelta(minutes=1)
        Game.objects.filter(pk=game.pk).update(expire_time=past.time(), expire_date=past.date())
        self.client.get(f"/games/easy/{game.pk}/")
        game.refresh_from_db()
        self.assertTrue(game.game_completed)
        self.assertEqual(game.lose_reason, "Timed out")

    def test_numbers_have_unique_digits_and_right_length(self):
        for mode, length in {"easy": 4, "medium": 5, "hard": 6, "blind": 4, "2d": 4}.items():
            with self.subTest(mode=mode):
                game = start_game(self.client, mode)
                self.assertEqual(len(game.number), length)
                self.assertEqual(len(set(game.number)), length)
                self.client.post(f"/games/{mode}/{game.pk}/forfeit/")

    def test_2d_numbers_share_the_pivot_digit(self):
        game = start_game(self.client, "2d")
        self.assertEqual(game.number[game.pivot], game.number2[game.pivot])
        self.assertEqual(len(set(game.number2)), 4)

    def test_2d_arrow_keys_know_the_shared_cell(self):
        game = start_game(self.client, "2d")
        page = self.client.get(f"/games/2d/{game.pk}/")
        self.assertContains(page, f"var pivot = {game.pivot};")
        self.assertContains(page, 'class="btn_ white row-item user-input-vertical"', count=3)
        for mode in ["easy", "blind"]:  # one row: the same arrow keys, no shared cell
            other = start_game(self.client, mode)
            self.assertContains(self.client.get(f"/games/{mode}/{other.pk}/"), "var pivot = null;")


class StreakAndStatsTests(TestCase):
    def test_first_win_starts_streak(self):
        client = logged_in_client()
        win(client, start_game(client, "easy"))
        streak = Streak.objects.get(user__username="player1")
        self.assertEqual(streak.streak, 1)
        self.assertEqual(streak.date, timezone.now().date() + datetime.timedelta(days=1))

    def test_second_win_same_day_does_not_extend(self):
        client = logged_in_client()
        win(client, start_game(client, "easy"))
        win(client, start_game(client, "medium"))
        self.assertEqual(Streak.objects.get(user__username="player1").streak, 1)

    def test_win_next_day_extends_and_missed_day_resets(self):
        client = logged_in_client()
        win(client, start_game(client, "easy"))
        Streak.objects.update(date=timezone.now().date(), streak=4)
        win(client, start_game(client, "medium"))
        self.assertEqual(Streak.objects.get().streak, 5)
        Streak.objects.update(date=timezone.now().date() - datetime.timedelta(days=2), streak=5)
        win(client, start_game(client, "hard"))
        self.assertEqual(Streak.objects.get().streak, 1)

    def test_footer_streak_shows_zero_after_lapse(self):
        client = logged_in_client()
        win(client, start_game(client, "easy"))
        Streak.objects.update(date=timezone.now().date() - datetime.timedelta(days=3), streak=5)
        self.assertContains(client.get("/play/"), "<span>🔥 0</span>", html=False)

    def test_streak_is_the_same_on_profile_footer_and_leaderboard(self):
        client = logged_in_client()
        win(client, start_game(client, "easy"))
        cases = {  # streak date (the day it must be extended by) -> streak shown
            timezone.now().date() + datetime.timedelta(days=1): 5,  # won today
            timezone.now().date(): 5,                               # won yesterday, today still counts
            timezone.now().date() - datetime.timedelta(days=1): 0,  # missed yesterday
        }
        for date, shown in cases.items():
            with self.subTest(date=date):
                Streak.objects.update(date=date, streak=5)
                self.assertContains(client.get("/user/player1/"), f'<h2 class="card-text">{shown} 🔥</h2>', html=False)
                self.assertContains(client.get("/play/"), f"<span>🔥 {shown}</span>", html=False)
                board = client.get("/leaderboard/?game_mode=easy")
                self.assertContains(board, f"<td>{shown} 🔥</td>" if shown else "<td>-</td>", html=False)

    def test_dailies_count_only_wins(self):
        client = logged_in_client()
        lost = start_game(client, "daily")
        client.post(f"/games/daily/{lost.pk}/forfeit/")
        Game.objects.filter(pk=lost.pk).update(date=timezone.now().date() - datetime.timedelta(days=1))
        win(client, start_game(client, "daily"))
        self.assertContains(client.get("/user/player1/"), '<h2 class="card-text">1 📅</h2>', html=False)
        self.assertContains(client.get("/play/"), "<span>📅 1</span>", html=False)
        self.assertContains(client.get("/leaderboard/?game_mode=daily"), "<td>1 📅</td>", html=False)


class EditProfileTests(TestCase):
    def setUp(self):
        self.client = logged_in_client()
        self.user = User.objects.get(username="player1")

    def edit(self, **changes):
        data = {"firstname": "First", "lastname": "Last", "email": "player1@example.com",
                "current_password": "", "new_password": ""}
        data.update(changes)
        return self.client.post("/account/edit/", data)

    def test_needs_login(self):
        response = Client().get("/account/edit/")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/login/"))
        self.assertEqual(Client().post("/account/edit/", {"email": "x@example.com"}).status_code, 302)

    def test_profile_links_to_edit_only_for_its_owner(self):
        button = 'href="/account/edit/" class="btn btn-sm btn-info"'
        self.assertContains(self.client.get("/user/player1/"), button)
        logged_in_client("other")
        self.assertNotContains(self.client.get("/user/other/"), button)  # someone else's profile

    def test_form_is_prefilled(self):
        page = self.client.get("/account/edit/")
        self.assertContains(page, 'value="First"')
        self.assertContains(page, 'value="player1@example.com"')

    def test_change_name_and_email(self):
        response = self.edit(firstname="  Jane ", lastname="Doe", email="jane@example.com", current_password=PASSWORD)
        self.assertRedirects(response, "/user/player1/", fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.last_name, self.user.email), ("Jane", "Doe", "jane@example.com"))
        self.assertTrue(self.user.check_password(PASSWORD))  # untouched

    def test_email_change_needs_the_current_password(self):
        for current in ["", "wrong-password"]:
            with self.subTest(current=current):
                self.assertContains(self.edit(email="thief@example.com", current_password=current), "Enter your current password", status_code=400)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "player1@example.com")
        self.assertEqual(self.edit(firstname="Jane").status_code, 302)  # a name alone needs no password

    def test_change_username(self):
        logged_in_client("other")
        win(self.client, start_game(self.client, "easy"))
        for username, message in {"ab": "3 to 20", "x" * 21: "3 to 20", "no spaces": "3 to 20", "<b>x</b>": "3 to 20",
                                  "OTHER": "already taken", "anonymous": "already taken"}.items():
            User.objects.get_or_create(username="Anonymous")
            with self.subTest(username=username):
                self.assertContains(self.edit(username=username, current_password=PASSWORD), message, status_code=400)
        self.assertContains(self.edit(username="new_name"), "Enter your current password", status_code=400)

        response = self.edit(username="new_name", current_password=PASSWORD)
        self.assertRedirects(response, "/user/new_name/", fetch_redirect_response=False)
        page = self.client.get("/user/new_name/")  # still logged in, same games and streak
        self.assertContains(page, "Create your avatar")
        self.assertEqual((page.context["player_stats"]["games_won"], page.context["streak"]), (1, 1))
        self.assertEqual(self.client.get("/user/player1/").status_code, 404)
        self.assertEqual(Client().post("/login/done/", {"username": "new_name", "password": PASSWORD}).status_code, 302)
        self.assertEqual(self.edit(username="New_Name", current_password=PASSWORD).status_code, 302)  # only the letter case

    def test_an_unchanged_email_is_never_checked(self):
        User.objects.create_user("twin", "Player1@example.com", PASSWORD)  # some old accounts share an email
        self.assertEqual(self.edit(firstname="Jane").status_code, 302)
        User.objects.filter(pk=self.user.pk).update(email="")  # or have none
        self.assertEqual(self.edit(email="", lastname="Doe").status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.last_name, self.user.email), ("First", "Doe", ""))

    def test_names_may_be_cleared(self):
        self.edit(firstname="", lastname="")
        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.last_name), ("", ""))
        self.assertContains(self.client.get("/user/player1/"), "player1")  # initials fall back to the username

    def test_email_checks_match_signup(self):
        logged_in_client("other")
        cases = {
            "not-an-email": "Email is invalid",
            "": "Email is invalid",
            "a" * 45 + "@example.com": "Email is invalid",
            "other@example.com": "Email is already registered!",
            "OTHER@Example.com": "Email is already registered!",
        }
        for email, message in cases.items():
            with self.subTest(email=email):
                response = self.edit(email=email)
                self.assertContains(response, message, status_code=400)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "player1@example.com")

    def test_keeping_own_email_in_other_case_is_fine(self):
        self.assertEqual(self.edit(email="Player1@Example.com").status_code, 302)

    def test_too_long_name_is_rejected(self):
        self.assertContains(self.edit(firstname="x" * 151), "Name is too long", status_code=400)

    def test_change_password_keeps_this_session_logged_in(self):
        other_session = Client()
        other_session.post("/login/done/", {"username": "player1", "password": PASSWORD})
        self.edit(current_password=PASSWORD, new_password="brand-new-pass")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("brand-new-pass"))
        self.assertEqual(self.client.get("/account/edit/").status_code, 200)  # still logged in here
        self.assertEqual(other_session.get("/account/edit/").status_code, 302)  # other devices are logged out
        self.assertEqual(Client().post("/login/done/", {"username": "player1", "password": "brand-new-pass"}).status_code, 302)

    def test_password_change_needs_the_current_password(self):
        for current in ["", "wrong-password"]:
            with self.subTest(current=current):
                response = self.edit(current_password=current, new_password="brand-new-pass")
                self.assertContains(response, "Enter your current password", status_code=400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_short_new_password_is_rejected(self):
        response = self.edit(current_password=PASSWORD, new_password="short")
        self.assertContains(response, "less than 8 characters", status_code=400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_failed_edit_changes_nothing(self):
        self.edit(firstname="Changed", email="bad", current_password=PASSWORD, new_password="brand-new-pass")
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "First")
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_username_cannot_be_changed(self):
        self.edit(username="hacker")
        self.assertTrue(User.objects.filter(username="player1").exists())

    def test_games_and_streak_survive_an_edit(self):
        win(self.client, start_game(self.client, "easy"))
        self.edit(firstname="New", current_password=PASSWORD, new_password="brand-new-pass")
        self.assertEqual(Game.objects.filter(user=self.user, game_won=True).count(), 1)
        self.assertEqual(Streak.objects.get(user=self.user).streak, 1)


def past_game(user, mode="easy", won=True, tries=5, seconds=120, day=0):
    """A finished game `day` days ago (0 = today)."""
    date = timezone.now().date() - datetime.timedelta(days=day)
    game = Game.objects.create_game(user=user, game_mode=mode, number="1234", expire_duration=15)
    Game.objects.filter(pk=game.pk).update(date=date, game_completed=True, game_won=won, number_of_tries=tries,
                                           duration=datetime.timedelta(seconds=seconds))
    return game


class AchievementTests(TestCase):
    def setUp(self):
        self.client = logged_in_client()
        self.user = User.objects.get(username="player1")

    def earned(self, user=None):
        return set(achievements.evaluate(user or self.user)[0])

    def stats(self):
        return achievements.evaluate(self.user)[1]

    def test_perfect_month_needs_every_daily_of_a_calendar_month(self):
        today = timezone.now().date()
        last_month_end = today.replace(day=1) - datetime.timedelta(days=1)
        first = (today - last_month_end).days  # days ago of last month's final day
        for day in range(first, first + last_month_end.day):
            past_game(self.user, "daily", day=day)
        self.assertEqual(self.stats()["perfect_month"], 1)
        self.assertIn(("perfect_month", "gold"), self.earned())
        Game.objects.filter(user=self.user, date=last_month_end).delete()  # one day missed
        self.assertNotIn(("perfect_month", "gold"), self.earned())

    def test_reign_counts_days_at_number_one(self):
        rival = User.objects.create_user("rival", password=PASSWORD)
        guest = User.objects.get_or_create(username="Anonymous")[0]
        past_game(self.user, "easy", tries=5, day=40)
        past_game(guest, "easy", tries=1, day=35)  # guests never hold #1
        past_game(rival, "easy", tries=3, day=10)  # takes #1 from player1 after 30 days
        past_game(self.user, "easy", tries=4, day=5)  # not better than the rival's
        past_game(self.user, "hard", tries=5, day=8)  # #1 on hard for 8 days
        self.assertEqual(self.stats()["reign"], 38)
        self.assertIn(("reign", "silver"), self.earned())
        self.assertEqual(achievements.evaluate(rival)[1]["reign"], 10)

    def test_badges_earned_while_away_get_the_day_they_were_earned(self):
        def shown(code):
            tiers = self.client.get(f"/user/player1/achievements/{code}/").context["family"]["tiers"]
            return [(now - t["earned_at"]).days for t in tiers if t["earned"]]

        now = timezone.now()
        past_game(self.user, "easy", tries=5, day=40)  # at #1 since: 7 days on day 33 ago, 30 on day 10 ago
        for days_ago in (20, 9, 4):
            fan = User.objects.create_user(f"fan{days_ago}", password=PASSWORD)
            Follow.objects.create(follower=fan, following=self.user)
            Follow.objects.filter(follower=fan).update(created_at=now - datetime.timedelta(days=days_ago))
        self.assertEqual((shown("reign"), shown("popular")), ([33, 10], [4]))  # right before they are saved

        game = past_game(self.user, "easy", tries=6, day=0)
        achievements.award(self.user, game)
        self.assertEqual(Achievement.objects.filter(user=self.user, code__in=["reign", "popular"]).count(), 3)
        self.assertEqual((shown("reign"), shown("popular")), ([33, 10], [4]))  # and after
        self.assertEqual(Achievement.objects.get(user=self.user, code="wins").earned_at.date(), now.date())

    def test_achievement_page_shows_tiers_progress_and_unlocks(self):
        past_game(self.user, "easy")  # Winner bronze
        own = self.client.get("/user/player1/achievements/wins/")
        self.assertContains(own, achievements.ABOUT["wins"])
        self.assertContains(own, "✓ Earned")
        self.assertContains(own, "1 / 100")  # progress to silver
        self.assertContains(own, "Dragon")  # Winner gold unlocks the dragon pet
        other = Client().get("/user/player1/achievements/wins/")
        self.assertContains(other, "✓ Earned")
        self.assertNotContains(other, "1 / 100")  # progress is only on your own page
        self.assertEqual(self.client.get("/user/player1/achievements/nope/").status_code, 404)
        self.assertContains(self.client.get("/user/player1/achievements/"), "/user/player1/achievements/wins/")
        self.assertEqual(set(achievements.ABOUT), set(achievements.FAMILY))

    def test_mythic_tier_draws_and_shows(self):
        found = {("unbeaten", tier): None for tier in achievements.TIERS}
        with mock.patch.object(achievements, "evaluate", return_value=(found, {})):
            page = self.client.get("/user/player1/").content.decode()
        self.assertIn('class="nb nb-mythic"', page)
        self.assertIn("nb-text-mythic", page)

    def test_families_are_well_formed(self):
        codes = [f[0] for f in achievements.FAMILIES]
        self.assertEqual(len(codes), len(set(codes)))
        for code, name, what, thresholds in achievements.FAMILIES:
            with self.subTest(code=code):
                self.assertEqual(len(thresholds), len(achievements.TIERS))
                values = [t for t in thresholds if t is not None]
                self.assertTrue(values)
                order = sorted(values, reverse=code in achievements.LOWER_IS_BETTER)
                self.assertEqual(values, order)  # higher tiers are harder
                self.assertLessEqual(len(code), 30)
        tiers = [t for f in achievements.FAMILIES for t in f[3] if t is not None]
        easy = sum(f[3][0] is not None and f[3][0] <= 3 and f[0] not in achievements.LOWER_IS_BETTER for f in achievements.FAMILIES)
        very_hard = sum(t is not None for f in achievements.FAMILIES for t in f[3][2:])
        self.assertGreater(very_hard, easy * 3)  # most badges are hard
        self.assertGreater(len(tiers), 80)

    def test_counts(self):
        past_game(self.user, "hard", tries=3, seconds=50)
        past_game(self.user, "blind", tries=6, seconds=25)
        past_game(self.user, "2d", tries=4, seconds=200)
        past_game(self.user, "easy", tries=1, seconds=10)
        past_game(self.user, "medium", won=False, tries=7)
        s = self.stats()
        expected = dict(veteran=5, wins=4, hard_wins=1, blind_wins=1, wins_2d=1, medium_wins=0, lucky=1,
                        sharpshooter=2, hard_precision=1, blind_instinct=1, vision_2d=1, quick=3, lightning=2,
                        hard_fast=1, flawless=1, all_rounder=0, regular=1, marathon=4)
        for key, value in expected.items():
            with self.subTest(stat=key):
                self.assertEqual(s[key], value)

    def test_all_rounder_needs_every_mode(self):
        for mode in MODES[:-1]:
            past_game(self.user, mode)
        self.assertEqual(self.stats()["all_rounder"], 0)
        past_game(self.user, "2d")
        self.assertEqual(self.stats()["all_rounder"], 1)
        self.assertIn(("all_rounder", "bronze"), self.earned())

    def test_unbeaten_resets_on_a_loss_but_keeps_the_best(self):
        for won in [True, True, True, False, True]:
            past_game(self.user, won=won)
        self.assertEqual(self.stats()["unbeaten"], 3)

    def test_day_runs(self):
        for day in [10, 9, 8, 5, 4, 4, 0]:  # 3 days in a row, a gap, 2 days (two wins on one), a gap, today
            past_game(self.user, "daily", day=day)
        s = self.stats()
        self.assertEqual(s["on_fire"], 3)
        self.assertEqual(s["daily_run"], 3)
        self.assertEqual(s["dailies"], 7)
        self.assertEqual(s["regular"], 6)
        self.assertIn(("on_fire", "bronze"), self.earned())

    def test_losses_do_not_count_for_win_runs(self):
        past_game(self.user, day=2)
        past_game(self.user, won=False, day=1)
        past_game(self.user, day=0)
        self.assertEqual(self.stats()["on_fire"], 1)

    def test_games_without_a_duration_are_not_fast(self):
        game = past_game(self.user, seconds=5)
        Game.objects.filter(pk=game.pk).update(duration=None)
        self.assertEqual(self.stats()["lightning"], 0)

    def test_badge_is_credited_to_the_game_that_crossed_the_threshold(self):
        games = [past_game(self.user, day=1) for _ in range(25)]
        found, _ = achievements.evaluate(self.user)
        self.assertEqual(found[("wins", "bronze")], games[0].pk)
        self.assertEqual(found[("marathon", "bronze")], games[24].pk)

    def test_past_games_count_without_saving_anything(self):
        for _ in range(100):
            past_game(self.user)
        self.assertIn(("wins", "silver"), self.earned())
        page = self.client.get("/user/player1/")
        self.assertContains(page, "Winner")
        self.assertFalse(Achievement.objects.exists())  # viewing a profile writes nothing

    def test_profile_shows_best_tier_per_family_hardest_first(self):
        for _ in range(100):
            past_game(self.user, seconds=20, tries=3)
        shown = [(b["code"], b["tier"]) for b in self.client.get("/user/player1/").context["badges"]]
        self.assertEqual(len(shown), len({code for code, _ in shown}))
        tier_order = [achievements.TIERS.index(t) for _, t in shown]
        self.assertEqual(tier_order, sorted(tier_order, reverse=True))
        self.assertIn(("lightning", "silver"), shown)
        self.assertNotIn(("lightning", "bronze"), shown)

    def test_progress_only_on_own_page(self):
        past_game(self.user)
        own = self.client.get("/user/player1/achievements/")
        self.assertContains(own, "1 / 100 for silver")  # Winner: 1 win, silver at 100
        self.assertContains(own, 'class="nb nb-bronze"')  # earned, in colour
        self.assertContains(own, "nb-locked", count=len(achievements.FAMILIES) - 1)  # the rest greyed
        other = Client().get("/user/player1/achievements/")
        self.assertNotContains(other, "for silver")
        self.assertContains(other, "Winner")
        self.assertNotContains(other, "nb-locked")  # others see only what was earned
        self.assertNotContains(other, "Lightning")
        logged_in_client("other")
        self.assertContains(self.client.get("/user/other/"), "No achievements yet")
        self.assertContains(self.client.get("/user/other/"), "/user/other/achievements/")  # See all

    def test_profile_shows_the_hardest(self):
        found = {(code, "bronze"): None for code, _, _, t in achievements.FAMILIES if t[0] is not None}
        found[("flawless", "silver")] = None
        with mock.patch.object(achievements, "evaluate", return_value=(found, {})):
            page = self.client.get("/user/player1/").content.decode()
        self.assertEqual(page.count('class="nb-tile"'), 16)  # CSS shows as many as fit in one row
        self.assertLess(page.index("Flawless"), page.index("Lightning"))  # silver before bronze

    def test_every_badge_draws_valid_svg(self):
        from xml.etree import ElementTree
        for code, *_ in achievements.FAMILIES:
            for tier in achievements.TIERS:
                with self.subTest(code=code, tier=tier):
                    ElementTree.fromstring(str(badge_art.svg(code, tier)))

    def test_win_shows_toast_and_saves_badges(self):
        response = win(self.client, start_game(self.client, "easy"))
        self.assertContains(response, "New achievement")
        self.assertContains(response, "Winner")
        self.assertTrue(Achievement.objects.filter(user=self.user, code="wins", tier="bronze").exists())
        second = win(self.client, start_game(self.client, "easy"))
        self.assertNotContains(second, "Winner (bronze)")

    def test_toast_only_for_badges_this_game_earned(self):
        for _ in range(9):
            past_game(self.user, day=3)  # Winner bronze was earned days ago, never saved
        response = win(self.client, start_game(self.client, "easy"))  # 10th win, but the first today
        self.assertNotContains(response, "Winner (bronze)")
        self.assertNotContains(response, "Marathon")
        self.assertTrue(Achievement.objects.filter(code="wins", tier="bronze").exists())  # saved now, quietly

    def test_loss_can_earn_a_badge(self):
        for _ in range(49):
            past_game(self.user, won=False)
        game = start_game(self.client, "easy")
        response = self.client.post(f"/games/easy/{game.pk}/forfeit/")
        self.assertContains(response, "Veteran")

    def test_leaderboard_badge_stays_after_losing_the_spot(self):
        win(self.client, start_game(self.client, "easy"))  # #1 on an empty board
        self.assertIn(("podium", "gold"), self.earned())
        Leaderboard.objects.all().delete()
        self.assertIn(("podium", "gold"), self.earned())
        shown = [(b["code"], b["tier"]) for b in self.client.get("/user/player1/").context["badges"]]
        self.assertEqual(shown[:2], [("lucky", "gold"), ("podium", "gold")])  # gold first, in list order

    def test_board_collector(self):
        for mode in ["easy", "medium"]:
            win(self.client, start_game(self.client, mode))
        self.assertIn(("collector", "silver"), self.earned())
        self.assertNotIn(("collector", "gold"), self.earned())

    def test_guests_collect_no_badges(self):
        win(Client(), start_game(Client(), "easy"))
        guest = Client()
        response = win(guest, start_game(guest, "easy"))
        self.assertNotContains(response, "New achievement")
        self.assertFalse(Achievement.objects.exists())
        self.assertContains(self.client.get("/user/Anonymous/"), "No achievements yet")

    def test_an_achievements_error_never_breaks_the_game(self):
        game = start_game(self.client, "easy")
        with mock.patch("play.achievements.evaluate", side_effect=RuntimeError("boom")), \
                self.assertLogs("django", level="ERROR"):
            response = win(self.client, game)
        self.assertEqual(response.status_code, 200)
        game.refresh_from_db()
        self.assertTrue(game.game_won)
        self.assertTrue(Leaderboard.objects.filter(game=game).exists())
        self.assertFalse(Achievement.objects.exists())

    def test_resent_winning_guess_does_not_award_twice(self):
        game = start_game(self.client, "easy")
        win(self.client, game)
        again = win(self.client, game)
        self.assertNotContains(again, "New achievement")
        self.assertEqual(Achievement.objects.filter(code="wins", tier="bronze").count(), 1)

    def test_deleting_a_game_keeps_the_badge(self):
        win(self.client, start_game(self.client, "easy"))
        Game.objects.all().delete()
        self.assertTrue(Achievement.objects.filter(code="wins").exists())


class AvatarCardTests(TestCase):
    def setUp(self):
        self.client = logged_in_client()

    def test_only_players_without_an_avatar_see_it_on_the_main_page(self):
        self.assertContains(self.client.get("/"), "Pick your avatar")
        self.assertNotContains(self.client.get("/play/"), "Pick your avatar")
        self.assertNotContains(Client().get("/"), "Pick your avatar")
        self.client.post("/account/avatar/", {"starter": "3"})
        self.assertNotContains(self.client.get("/"), "Pick your avatar")

    def test_closing_it_hides_it(self):
        self.client.cookies["no_avatar_card"] = "1"
        self.assertNotContains(self.client.get("/"), "Pick your avatar")

    def test_every_ready_made_avatar_is_free_and_can_be_saved(self):
        for i, parts in enumerate(avatars.STARTERS):
            full = {**avatars.DEFAULT, **parts}
            self.assertEqual(avatars.clean(full, set()), full)
            self.assertEqual(self.client.post("/account/avatar/", {"starter": str(i)}).status_code, 204)
            self.assertEqual(Avatar.objects.get().parts, full)

    def test_a_wrong_number_saves_nothing(self):
        for bad in ["12", "-1", "x", "1.5"]:
            self.assertEqual(self.client.post("/account/avatar/", {"starter": bad}).status_code, 400)
        self.assertFalse(Avatar.objects.exists())

    def test_customize_opens_the_editor_with_that_avatar(self):
        page = self.client.get("/account/avatar/?starter=1&tab=hat")
        self.assertContains(page, '<input type="hidden" name="hair" value="puffs">')
        self.assertEqual(self.client.get("/account/avatar/?starter=99").status_code, 200)
        self.assertFalse(Avatar.objects.exists())


class AvatarTests(TestCase):
    def setUp(self):
        self.client = logged_in_client()
        self.user = User.objects.get(username="player1")

    def save(self, **parts):
        return self.client.post("/account/avatar/", {**avatars.DEFAULT, **parts})

    def test_every_option_draws_valid_svg(self):
        from xml.etree import ElementTree
        for slot, options in avatars.PARTS.items():
            for key in options:
                with self.subTest(slot=slot, option=key):
                    ElementTree.fromstring(str(avatars.svg({**avatars.DEFAULT, slot: key}, 64)))  # well-formed XML

    def test_every_premium_part_needs_a_real_badge(self):
        tiers = {(f[0], t) for f in achievements.FAMILIES for t, v in zip(achievements.TIERS, f[3]) if v is not None}
        tiers |= {("ev_" + key, "any") for key in events.EVENTS}  # event items: that event's badge from any year
        premium = [o[2] for options in avatars.PARTS.values() for o in options.values() if o[2]]
        self.assertGreaterEqual(len(premium), 10)
        for badge in premium:
            self.assertIn(badge, tiers)
        for slot, options in avatars.PARTS.items():
            self.assertIsNone(options[avatars.DEFAULT[slot]][2], slot)  # defaults are free

    def test_no_avatar_keeps_initials_and_offers_to_create_one(self):
        page = self.client.get("/user/player1/")
        self.assertContains(page, "FL")  # First Last
        self.assertContains(page, "Create your avatar")
        self.assertNotContains(page, '<svg class="avatar"')
        logged_in_client("other")
        self.assertNotContains(self.client.get("/user/other/"), "Create your avatar")

    def test_create_and_show_everywhere(self):
        response = self.save(hair="spiky", hair_color="pink", eyes="happy", glasses="round")
        self.assertRedirects(response, "/user/player1/", fetch_redirect_response=False)
        self.assertEqual(Avatar.objects.get(user=self.user).parts["hair"], "spiky")
        profile = self.client.get("/user/player1/")
        self.assertContains(profile, '<svg class="avatar" width="80"')
        self.assertContains(profile, "Edit avatar")
        self.assertContains(profile, '<svg class="avatar" width="24"')  # header menu
        self.assertContains(profile, '<svg class="avatar" width="22"')  # the menu's Profile row
        game = start_game(self.client, "easy")
        self.assertContains(win(self.client, game), '<svg class="avatar" width="18"')  # game stats
        self.assertContains(self.client.get(f"/games/easy/{game.pk}/"), '<svg class="avatar" width="18"')
        self.assertContains(self.client.get("/leaderboard/?game_mode=easy"), '<svg class="avatar" width="24"')

    def test_players_without_avatar_get_their_initial(self):
        game = start_game(self.client, "easy")
        self.assertContains(win(self.client, game), '>P</span> player1')
        self.assertContains(self.client.get("/user/player1/followers/"), 'class="nb-initial"')
        board = self.client.get("/leaderboard/?game_mode=easy").content.decode()
        self.assertNotIn('<svg class="avatar"', board)

    def test_change_avatar(self):
        self.save(hair="bun")
        self.save(hair="curly")
        self.assertEqual(Avatar.objects.get(user=self.user).parts["hair"], "curly")
        self.assertEqual(Avatar.objects.count(), 1)

    def test_editor_marks_locked_parts(self):
        page = self.client.get("/account/avatar/?tab=hat")
        self.assertContains(page, 'name="hat" value="crown" disabled>', html=False)
        self.assertContains(page, "🔒 Podium gold")

    def test_locked_part_cannot_be_saved(self):
        self.assertEqual(self.save(hat="crown").status_code, 400)
        self.assertFalse(Avatar.objects.exists())

    def test_badge_unlocks_its_part(self):
        win(self.client, start_game(self.client, "easy"))  # #1 on the board: Podium gold
        page = self.client.get("/account/avatar/?tab=hat")
        self.assertContains(page, 'name="hat" value="crown">', html=False)
        self.assertEqual(self.save(hat="crown").status_code, 302)

    def test_unknown_values_are_rejected(self):
        for slot, value in [("hair", "mullet"), ("background", "#000"), ("skin", '"><script>alert(1)</script>')]:
            with self.subTest(slot=slot):
                self.assertEqual(self.save(**{slot: value}).status_code, 400)
        self.assertEqual(self.save(hair="buzz", eyes="#ffffff").status_code, 400)  # colours only in colour slots
        self.assertFalse(Avatar.objects.exists())

    def test_custom_colours(self):
        self.assertEqual(self.save(hair_color="#12AB9F", skin="#7fff00").status_code, 302)
        parts = Avatar.objects.get(user=self.user).parts
        self.assertEqual((parts["hair_color"], parts["skin"]), ("#12ab9f", "#7fff00"))
        self.assertContains(self.client.get("/user/player1/"), 'fill="#12ab9f"')
        page = self.client.get("/account/avatar/")
        self.assertContains(page, 'name="hair_color" value="#12ab9f" checked', html=False)  # the custom swatch

    def test_preview(self):
        response = self.client.get("/account/avatar/preview/", {**avatars.DEFAULT, "hair": "long"})
        self.assertContains(response, '<svg class="avatar" width="140"')
        self.assertContains(response, 'hx-swap-oob="true"')  # the big preview, plus every tile redrawn
        self.assertEqual(self.client.get("/account/avatar/preview/", {"hair": "<x>"}).status_code, 400)
        self.assertEqual(self.client.get("/account/avatar/preview/", {"hat": "crown"}).status_code, 200)  # preview locked parts
        self.assertEqual(Client().get("/account/avatar/preview/").status_code, 302)

    def test_editor_needs_login(self):
        self.assertEqual(Client().get("/account/avatar/").status_code, 302)
        self.assertEqual(Client().post("/account/avatar/", avatars.DEFAULT).status_code, 302)
        self.assertFalse(Avatar.objects.exists())

    def test_preview_form_keeps_csrf_token_out_of_the_url(self):
        self.assertContains(self.client.get("/account/avatar/"), 'hx-params="not csrfmiddlewaretoken"')

    def test_editor_draws_only_the_open_tab_and_keeps_the_rest(self):
        self.save(hat="cowboy", pet="panda")
        page = self.client.get("/account/avatar/preview/", {**Avatar.objects.get(user=self.user).parts, "tab": "pet"})
        self.assertContains(page, 'name="pet" value="panda" checked', html=False)
        self.assertNotContains(page, 'type="radio" name="hat"')
        self.assertContains(page, '<input type="hidden" name="hat" value="cowboy">', html=False)

    def test_saved_looks(self):
        def add(client=self.client, **parts):
            return client.post("/account/avatar/looks/", {**avatars.DEFAULT, **parts})

        looks = self.user.looks
        self.assertContains(add(hair="spiky"), "Delete this look")
        self.assertFalse(Avatar.objects.filter(user=self.user).exists())  # saving a look doesn't change what you wear
        add(hair="spiky")  # the same look again
        self.assertEqual(looks.count(), 1)
        add(hair="curly")
        self.assertNotContains(add(hair="afro"), "Save look</button>")
        self.assertEqual(add(hair="long").status_code, 400)  # three for everyone
        with mock.patch.object(achievements, "evaluate", return_value=({("regular", "bronze"): None}, {})):
            self.assertEqual(add(hair="long").status_code, 200)  # one more with the badge
        self.assertEqual(looks.count(), 4)

        spiky = looks.get(parts__hair="spiky")
        page = self.client.get("/account/avatar/preview/", {"look": spiky.pk, "tab": "hair"}).content.decode()
        self.assertRegex(page, 'value="spiky" checked')
        other = logged_in_client("other")
        self.assertEqual(other.get("/account/avatar/preview/", {"look": spiky.pk}).status_code, 404)
        self.assertEqual(other.post("/account/avatar/looks/", {"delete": spiky.pk}).status_code, 404)
        self.assertEqual(self.client.post("/account/avatar/looks/", {"delete": spiky.pk}).status_code, 200)
        self.assertEqual(looks.count(), 3)
        self.assertEqual(add(hat="crown").status_code, 400)  # locked parts can't be saved
        self.assertEqual(Client().post("/account/avatar/looks/", avatars.DEFAULT).status_code, 302)

    def test_looks_unlock_with_real_badges(self):
        for code, tier in avatars.LOOK_BADGES:
            self.assertIn("One more look", [label for label, _, _ in avatars.unlocks(code)[tier]])

    def test_face_shape(self):
        self.assertContains(self.client.get("/account/avatar/?tab=face"), "Face shape")
        self.save(face_shape="slim")
        slim = Avatar.objects.get(user=self.user).parts
        self.assertEqual(slim["face_shape"], "slim")
        regular = {slot: key for slot, key in slim.items() if slot != "face_shape"}  # an avatar saved before shapes existed
        self.assertIn("scale(0.87 1)", avatars.svg(slim, 64))
        self.assertNotIn("scale(0.87 1)", avatars.svg(regular, 64))

    def test_randomize_uses_only_unlocked_parts(self):
        for _ in range(30):
            parts = avatars.randomize(set())
            self.assertEqual(avatars.clean(parts, set()), parts)  # every part real and free
        page = self.client.get("/account/avatar/preview/", {"random": 1, "tab": "hat"})
        self.assertContains(page, 'hx-swap-oob="true"')
        self.assertContains(page, '<input type="hidden" name="pet"', html=False)  # the whole look rides along to Save

    def test_mouth_lines_stay_visible_on_dark_skin(self):
        light = str(avatars.svg({**avatars.DEFAULT, "mouth": "soft", "skin": "tone1"}, 64))
        dark = str(avatars.svg({**avatars.DEFAULT, "mouth": "soft", "skin": "tone12"}, 64))
        self.assertIn('stroke="#1b0f0a"', light)
        self.assertIn('stroke="#f1b0a4"', dark)
        self.assertNotIn("__", dark)  # every placeholder filled

    def test_leaderboard_names_line_up(self):
        client = logged_in_client("avatar1")
        client.post("/account/avatar/", avatars.DEFAULT)
        win(client, start_game(client, "easy"))
        win(self.client, start_game(self.client, "easy"))  # player1 has no avatar
        board = self.client.get("/leaderboard/?game_mode=easy").content.decode()
        self.assertEqual(board.count('<td class="lb-avatar">'), 2)  # every row has the avatar cell, filled or empty
        self.assertIn('<td class="lb-avatar"></td>', board)

    def test_leaderboard_query_count_does_not_grow_with_rows(self):
        for name in ["avatar1", "avatar2", "avatar3"]:
            client = logged_in_client(name)
            client.post("/account/avatar/", avatars.DEFAULT)
            win(client, start_game(client, "easy"))
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as queries:
            page = self.client.get("/leaderboard/?game_mode=easy")
        self.assertEqual(page.content.decode().count('<svg class="avatar" width="24"'), 3)
        avatar_queries = [q["sql"] for q in queries if "play_avatar" in q["sql"]]
        self.assertEqual(len(avatar_queries), 2)  # the board (joined) and the navbar, not one per row


class SocialTests(TestCase):
    def setUp(self):
        self.alice = logged_in_client("alice")
        self.bob = logged_in_client("bobby")

    def follow(self, client, username):
        return client.post(f"/user/{username}/follow/")

    def test_follow_and_unfollow(self):
        response = self.follow(self.alice, "bobby")
        self.assertRedirects(response, "/user/bobby/", fetch_redirect_response=False)
        self.assertTrue(Follow.objects.filter(follower__username="alice", following__username="bobby").exists())
        page = self.alice.get("/user/bobby/")
        self.assertContains(page, "Unfollow")
        self.assertContains(page, "<b>1</b> follower<")
        self.follow(self.alice, "bobby")
        self.assertFalse(Follow.objects.exists())
        self.assertContains(self.alice.get("/user/bobby/"), "<b>0</b> followers")

    def test_follow_back_makes_friends(self):
        self.follow(self.alice, "bobby")
        self.assertContains(self.bob.get("/user/alice/"), "Follow back")
        self.assertContains(self.bob.get("/user/alice/"), "Follows you")
        self.follow(self.bob, "alice")
        self.assertContains(self.bob.get("/user/alice/"), "🤝 Friends")
        self.assertEqual(friend_ids(User.objects.get(username="alice")), {User.objects.get(username="bobby").pk})
        self.assertContains(self.alice.get("/user/alice/followers/"), "🤝 Friends")

    def test_cannot_follow_yourself_guests_or_the_guest_account(self):
        self.assertEqual(self.follow(self.alice, "alice").status_code, 400)
        start_game(Client(), "easy")  # creates the shared guest account
        self.assertEqual(self.follow(self.alice, "Anonymous").status_code, 400)
        self.assertEqual(self.follow(Client(), "alice").status_code, 302)  # to login
        self.assertEqual(self.follow(self.alice, "nobody").status_code, 404)
        self.assertEqual(self.alice.get("/user/bobby/follow/").status_code, 405)
        self.assertFalse(Follow.objects.exists())
        self.assertNotContains(self.alice.get("/user/alice/"), ">Follow<")

    def test_remove_a_follower(self):
        self.follow(self.bob, "alice")
        page = self.alice.get("/user/alice/followers/")
        self.assertContains(page, "bobby")
        self.assertContains(page, "Remove")
        self.assertNotContains(self.bob.get("/user/alice/followers/"), "Remove")  # only the owner can
        self.alice.post("/user/bobby/remove_follower/")
        self.assertFalse(Follow.objects.exists())

    def test_removing_only_touches_your_own_followers(self):
        carol = logged_in_client("carol")
        self.follow(self.bob, "carol")
        self.alice.post("/user/bobby/remove_follower/")
        self.assertTrue(Follow.objects.filter(following__username="carol").exists())

    def test_lists(self):
        self.follow(self.alice, "bobby")
        self.assertContains(self.bob.get("/user/alice/following/"), "bobby")
        self.assertContains(Client().get("/user/bobby/followers/"), "alice")  # public
        self.assertContains(Client().get("/user/alice/followers/"), "No followers yet.")
        self.assertEqual(Client().get("/user/nobody/followers/").status_code, 404)

    def test_new_followers_come_first_and_are_marked_once(self):
        def rows(client):
            return [(p["user"].username, p["new"]) for p in client.get("/user/bobby/followers/").context["people"]]

        self.alice.post("/user/bobby/follow/")
        self.assertEqual(rows(self.bob), [("alice", True)])
        for name in ["zoe", "carol"]:
            logged_in_client(name).post("/user/bobby/follow/")
        self.assertEqual(rows(self.alice), [("carol", False), ("zoe", False), ("alice", False)])  # only bobby sees what's new to him
        self.assertEqual(rows(self.bob), [("carol", True), ("zoe", True), ("alice", False)])
        self.assertNotContains(self.bob.get("/user/bobby/followers/"), "nb-fresh")

    def test_new_follower_marker_until_seen(self):
        self.follow(self.alice, "bobby")
        self.assertContains(self.bob.get("/play/"), 'title="New followers">1<')
        self.assertNotContains(self.alice.get("/play/"), "New followers")
        self.bob.get("/user/bobby/followers/")
        self.assertNotContains(self.bob.get("/play/"), "New followers")
        self.alice.get("/user/bobby/followers/")  # someone else looking doesn't mark it seen
        self.follow(logged_in_client("carol"), "bobby")
        self.alice.get("/user/bobby/followers/")
        self.assertContains(self.bob.get("/play/"), 'title="New followers">1<')

    def test_friends_leaderboard(self):
        carol = logged_in_client("carol")
        for client in [self.alice, self.bob, carol]:
            win(client, start_game(client, "easy"))
        self.follow(self.alice, "bobby")
        self.follow(self.bob, "alice")
        self.follow(self.alice, "carol")  # carol doesn't follow back: not a friend
        page = self.alice.get("/leaderboard/?game_mode=easy&friends=1")
        names = [lb.user.username for lb in page.context["top_games"]]
        self.assertEqual(sorted(names), ["alice", "bobby"])
        self.assertContains(page, "<b>Friends</b>", html=False)
        everyone = self.alice.get("/leaderboard/?game_mode=easy")
        self.assertEqual(len(everyone.context["top_games"]), 3)
        self.assertEqual(len(Client().get("/leaderboard/?game_mode=easy&friends=1").context["top_games"]), 3)  # guests: everyone

    def test_feed(self):
        self.assertContains(self.alice.get("/feed/"), "Follow players")
        self.follow(self.alice, "bobby")
        won = start_game(self.bob, "easy")
        win(self.bob, won)
        lost = start_game(self.bob, "medium")
        self.bob.post(f"/games/medium/{lost.pk}/forfeit/")
        mine = start_game(self.alice, "hard")
        win(self.alice, mine)
        feed = self.alice.get("/feed/")
        self.assertContains(feed, f"/games/easy/{won.pk}/")
        self.assertContains(feed, "Game forfeited")
        self.assertContains(feed, "earned")  # bobby's first-win badges
        self.assertNotContains(feed, f"/games/hard/{mine.pk}/")  # not your own games
        self.assertEqual(Client().get("/feed/").status_code, 302)

    def test_feed_skips_old_games_and_old_badges(self):
        self.follow(self.alice, "bobby")
        bob = User.objects.get(username="bobby")
        for _ in range(3):
            past_game(bob, day=30)
        win(self.bob, start_game(self.bob, "easy"))  # saves the old Winner badge now, quietly
        feed = self.alice.get("/feed/").content.decode()
        self.assertNotIn("Winner", feed)
        self.assertEqual(feed.count('class="fd-mode'), 1)  # just the new game

    def test_popular_badge(self):
        for name in ["fan1", "fan2", "fan3"]:
            self.follow(logged_in_client(name), "alice")
        found, stats = achievements.evaluate(User.objects.get(username="alice"))
        self.assertEqual(stats["popular"], 3)
        self.assertIn(("popular", "bronze"), found)

    def test_deleting_an_account_removes_its_follows(self):
        self.follow(self.alice, "bobby")
        User.objects.get(username="alice").delete()
        self.assertFalse(Follow.objects.exists())


class Reveal2DTests(TestCase):
    def test_2d_loss_shows_both_numbers(self):
        client = logged_in_client()
        game = start_game(client, "2d")
        for response in [client.post(f"/games/2d/{game.pk}/forfeit/"), client.get(f"/games/2d/{game.pk}/")]:
            page = response.content.decode()
            self.assertIn("Correct numbers:", page)
            shown = re.findall(r'<button class="btn_ yellow row-item center-logo" disabled>(\d)</button>', page)
            # the cross: the across number, with the down number's other three digits around it
            across = game.number
            down = [game.number2[i] for i in range(4) if i != game.pivot]
            self.assertEqual(len(shown), 7)
            self.assertEqual(sorted(shown), sorted(across + "".join(down)))
            self.assertIn(across, "".join(shown))

    def test_2d_win_shows_no_answer(self):
        client = logged_in_client()
        game = start_game(client, "2d")
        self.assertNotContains(win(client, game), "Correct numbers:")


class GuestTests(TestCase):
    def test_guest_can_play_and_win(self):
        game = start_game(self.client, "easy")
        self.assertEqual(game.user.username, "Anonymous")
        win(self.client, game)
        game.refresh_from_db()
        self.assertTrue(game.game_won)
        self.assertFalse(Leaderboard.objects.exists())

    def test_guest_daily_is_same_for_everyone_and_unchanged(self):
        first, second = start_game(Client(), "daily"), start_game(Client(), "daily")
        today = datetime.datetime.now(datetime.timezone.utc).date()
        self.assertEqual(first.number, second.number)
        self.assertEqual(first.number, original_daily_number(today))


class LeaderboardTests(TestCase):
    def setUp(self):
        self.client = logged_in_client()

    def test_fewer_tries_rank_higher(self):
        slow, fast = logged_in_client("slow"), logged_in_client("fast")
        game = start_game(slow, "easy")
        guess(slow, game, wrong(game.number))
        win(slow, game)
        win(fast, start_game(fast, "easy"))
        ranks = {lb.user.username: lb.rank for lb in Leaderboard.objects.filter(game_mode="easy")}
        self.assertEqual(ranks, {"fast": 1, "slow": 2})
        self.assertContains(self.client.get("/leaderboard/?game_mode=easy"), "fast")

    def test_every_mode_has_a_leaderboard_tab(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                response = self.client.get(f"/leaderboard/?game_mode={mode}")
                self.assertEqual(response.context["game_mode"], mode)
                self.assertEqual(sorted(response.context["other_modes"] + [mode]), sorted(MODES))
        self.assertEqual(self.client.get("/leaderboard/?game_mode=1v1").context["game_mode"], "easy")
        self.assertEqual(self.client.get("/games/1v1/").status_code, 404)

    def fill(self, count, tries=3, seconds=60):
        """Put `count` won games on the easy leaderboard, ranks 1..count, all equally good."""
        user = User.objects.create_user("filler", password=PASSWORD)
        for rank in range(1, count + 1):
            game = Game.objects.create_game(user=user, game_mode="easy", number="1234", expire_duration=15)
            Game.objects.filter(pk=game.pk).update(number_of_tries=tries, game_won=True, game_completed=True,
                                                   duration=datetime.timedelta(seconds=seconds + rank))
            Leaderboard.objects.create_leaderboard_item(Game.objects.get(pk=game.pk), user, "easy", rank)

    def ranks(self):
        return [(e.rank, e.user.username) for e in Leaderboard.objects.filter(game_mode="easy").order_by("rank")]

    def test_full_board_stays_at_20_when_a_better_game_arrives(self):
        self.fill(20)
        win(self.client, start_game(self.client, "easy"))
        ranks = self.ranks()
        self.assertEqual(len(ranks), 20)
        self.assertEqual([r for r, _ in ranks], list(range(1, 21)))
        self.assertEqual(ranks[0][1], "player1")

    def test_board_already_at_21_is_trimmed_on_next_win(self):
        self.fill(21)
        game = start_game(self.client, "easy")
        for _ in range(5):
            guess(self.client, game, wrong(game.number))
        win(self.client, game)  # 6 tries: too slow to make the board
        ranks = self.ranks()
        self.assertEqual([r for r, _ in ranks], list(range(1, 21)))
        self.assertNotIn("player1", [u for _, u in ranks])

    def test_middle_insert_shifts_the_rest_down(self):
        self.fill(4)
        Game.objects.filter(leaderboard__rank__gte=3).update(number_of_tries=5)  # board: 3, 3, 5, 5 tries
        game = start_game(self.client, "easy")
        for _ in range(3):
            guess(self.client, game, wrong(game.number))
        win(self.client, game)  # 4 tries
        self.assertEqual(self.ranks(), [(1, "filler"), (2, "filler"), (3, "player1"), (4, "filler"), (5, "filler")])

    def test_tie_keeps_earlier_entry_ahead(self):
        self.fill(1, tries=1)
        win(self.client, start_game(self.client, "easy"))
        self.assertEqual(self.ranks(), [(1, "player1"), (2, "filler")])  # filler took 61s
        player_game = Leaderboard.objects.get(user__username="player1").game
        Game.objects.filter(leaderboard__user__username="filler").update(duration=player_game.duration)
        other = logged_in_client("other")
        game = start_game(other, "easy")
        guess(other, game, wrong(game.number))
        win(other, game)  # re-ranks the board
        self.assertEqual(self.ranks(), [(1, "player1"), (2, "filler"), (3, "other")])


class DuplicateGuessTests(TestCase):
    """A guess resent on a bad connection must only count once."""

    def setUp(self):
        self.client = logged_in_client()

    def send(self, game, digits, try_number):
        data = {f"input_cell{i}": d for i, d in enumerate(digits)}
        if game.game_mode == "2d":
            data.update({f"input_cell2_{i}": d for i, d in enumerate(digits)})
        if try_number is not None:
            data["try_number"] = str(try_number)
        return self.client.post(f"/games/{game.game_mode}/{game.pk}/submit/", data)

    def test_resent_guess_counts_once_in_every_mode(self):
        for mode in ["easy", "medium", "hard", "daily", "blind", "2d"]:
            with self.subTest(mode=mode):
                game = start_game(self.client, mode)
                digits = wrong(game.number)
                for _ in range(3):
                    self.assertEqual(self.send(game, digits, try_number=1).status_code, 200)
                game.refresh_from_db()
                self.assertEqual(game.number_of_tries, 1)
                self.assertEqual(len(game.tries), 1)
                self.send(game, digits, try_number=2)
                game.refresh_from_db()
                self.assertEqual(game.number_of_tries, 2)
                self.client.post(f"/games/{mode}/{game.pk}/forfeit/")

    def test_stale_or_future_try_number_is_ignored(self):
        game = start_game(self.client, "easy")
        self.send(game, wrong(game.number), try_number=1)
        for stale in [0, 1, 3, 99, "abc"]:
            self.send(game, wrong(game.number), try_number=stale)
        game.refresh_from_db()
        self.assertEqual(game.number_of_tries, 1)

    def test_resent_winning_guess_does_not_duplicate_leaderboard(self):
        game = start_game(self.client, "easy")
        self.send(game, game.number, try_number=1)
        self.send(game, game.number, try_number=1)
        self.assertEqual(Leaderboard.objects.filter(game=game).count(), 1)

    def test_pages_open_before_this_change_still_work(self):
        # a page loaded before the update has no try_number field
        game = start_game(self.client, "easy")
        self.send(game, wrong(game.number), try_number=None)
        self.send(game, game.number, try_number=None)
        game.refresh_from_db()
        self.assertTrue(game.game_won)
        self.assertEqual(game.number_of_tries, 2)

    def test_form_and_response_carry_the_next_try_number(self):
        for mode in ["easy", "blind", "2d"]:
            with self.subTest(mode=mode):
                game = start_game(self.client, mode)
                page = self.client.get(f"/games/{mode}/{game.pk}/").content.decode()
                self.assertIn('name="try_number" value="1"', page)
                self.assertIn('hx-disabled-elt="find [type=submit]"', page)
                response = self.send(game, wrong(game.number), try_number=1).content.decode()
                self.assertIn('name="try_number" value="2" hx-swap-oob="true"', response)
                self.client.post(f"/games/{mode}/{game.pk}/forfeit/")

    def test_htmx_is_served_locally(self):
        page = self.client.get("/").content.decode()
        self.assertNotIn("unpkg.com", page)
        self.assertIn("play/js/htmx.min.js", page)
        self.assertIn("Numble نمبل", page)  # guards against encoding damage when editing templates

    def test_swapped_scripts_do_not_redeclare_variables(self):
        # htmx 2 runs scripts from swapped content globally: `let`/`const` there throw on the 2nd guess
        import re
        from pathlib import Path
        for path in (Path(__file__).parent / "templates" / "play").glob("htmx-*.html"):
            with self.subTest(template=path.name):
                scripts = "".join(re.findall(r"<script>(.*?)</script>", path.read_text(encoding="utf-8"), re.S))
                code = "\n".join(line for line in scripts.splitlines() if not line.strip().startswith("//"))
                self.assertIsNone(re.search(r"\b(let|const)\s", code))


def set_start(game, minutes_ago, expires_in_minutes=15):
    """Pretend the game started `minutes_ago` minutes ago (timestamps stored in UTC)."""
    start = timezone.now() - datetime.timedelta(minutes=minutes_ago)
    expire = start + datetime.timedelta(minutes=expires_in_minutes)
    Game.objects.filter(pk=game.pk).update(date=start.date(), start_time=start.time(),
                                           expire_date=expire.date(), expire_time=expire.time())


def utc_start(game):
    return datetime.datetime.combine(game.date, game.start_time, tzinfo=datetime.timezone.utc)


def digits_not_in(number, count=4):
    return "".join([d for d in "0123456789" if d not in number][:count])


class GameLogicFixTests(TestCase):
    def setUp(self):
        self.client = logged_in_client()

    def test_2d_last_try_needs_both_numbers_to_win(self):
        game = start_game(self.client, "2d")
        for _ in range(6):
            guess(self.client, game, wrong(game.number), wrong(game.number2))
        guess(self.client, game, game.number, wrong(game.number2))
        game.refresh_from_db()
        self.assertTrue(game.game_completed)
        self.assertFalse(game.game_won)
        self.assertEqual(game.lose_reason, "No more tries left")
        self.assertFalse(Leaderboard.objects.filter(game=game).exists())

    def test_2d_last_try_with_both_numbers_wins(self):
        game = start_game(self.client, "2d")
        for _ in range(6):
            guess(self.client, game, wrong(game.number), wrong(game.number2))
        win(self.client, game)
        game.refresh_from_db()
        self.assertTrue(game.game_won)
        self.assertEqual(game.number_of_tries, 7)

    def test_2d_second_number_right_first_wrong_is_not_a_win(self):
        game = start_game(self.client, "2d")
        guess(self.client, game, wrong(game.number), game.number2)
        game.refresh_from_db()
        self.assertFalse(game.game_completed)

    def test_forfeit_records_real_duration(self):
        game = start_game(self.client, "easy")
        set_start(game, minutes_ago=3)
        self.client.post(f"/games/easy/{game.pk}/forfeit/")
        game.refresh_from_db()
        self.assertGreaterEqual(game.duration, datetime.timedelta(minutes=3))
        self.assertLess(game.duration, datetime.timedelta(minutes=4))

    def test_timeout_records_15_minutes_on_every_path(self):
        paths = {
            "submit": lambda g: guess(self.client, g, wrong(g.number)),
            "view": lambda g: self.client.get(f"/games/easy/{g.pk}/"),
            "start": lambda g: self.client.get("/games/easy/"),
        }
        for name, trigger in paths.items():
            with self.subTest(path=name):
                game = start_game(self.client, "easy")
                set_start(game, minutes_ago=20)
                trigger(game)
                game.refresh_from_db()
                self.assertTrue(game.game_completed)
                self.assertEqual(game.lose_reason, "Timed out")
                self.assertEqual(game.duration, datetime.timedelta(minutes=15))

    def test_timeout_across_midnight(self):
        game = start_game(self.client, "easy")
        start = datetime.datetime(2026, 1, 1, 23, 55, tzinfo=datetime.timezone.utc)
        expire = start + datetime.timedelta(minutes=15)
        Game.objects.filter(pk=game.pk).update(date=start.date(), start_time=start.time(),
                                               expire_date=expire.date(), expire_time=expire.time())
        self.client.get(f"/games/easy/{game.pk}/")
        game.refresh_from_db()
        self.assertEqual(game.duration, datetime.timedelta(minutes=15))

    def test_clock_starts_when_the_board_appears(self):
        game = start_game(self.client, "easy")
        set_start(game, minutes_ago=3)
        logged_in_client("someone_else").get(f"/games/easy/{game.pk}/")  # others watching don't touch it
        game.refresh_from_db()
        self.assertGreaterEqual(timezone.now() - utc_start(game), datetime.timedelta(minutes=3))

        self.client.get(f"/games/easy/{game.pk}/")  # the player opens the board: clock restarts
        game.refresh_from_db()
        self.assertLess(timezone.now() - utc_start(game), datetime.timedelta(seconds=5))

        guess(self.client, game, wrong(game.number))
        set_start(game, minutes_ago=3)
        self.client.get(f"/games/easy/{game.pk}/")  # after a guess, reopening changes nothing
        game.refresh_from_db()
        self.assertGreaterEqual(timezone.now() - utc_start(game), datetime.timedelta(minutes=3))

    def test_expired_game_is_replaced_by_a_fresh_one(self):
        for mode in ["easy", "medium", "hard", "blind", "2d"]:
            with self.subTest(mode=mode):
                old = start_game(self.client, mode)
                set_start(old, minutes_ago=20)
                new = start_game(self.client, mode)
                self.assertNotEqual(new.pk, old.pk)
                self.assertFalse(new.game_completed)
                old.refresh_from_db()
                self.assertEqual(old.lose_reason, "Timed out")
                self.client.post(f"/games/{mode}/{new.pk}/forfeit/")

    def test_unexpired_game_is_still_resumed(self):
        game = start_game(self.client, "easy")
        set_start(game, minutes_ago=10)
        self.assertEqual(start_game(self.client, "easy").pk, game.pk)

    def test_expired_daily_is_still_todays_only_daily(self):
        daily = start_game(self.client, "daily")
        set_start(daily, minutes_ago=20)
        Game.objects.filter(pk=daily.pk).update(date=timezone.now().date())
        again = start_game(self.client, "daily")
        self.assertEqual(again.pk, daily.pk)
        again.refresh_from_db()
        self.assertEqual(again.lose_reason, "Timed out")

    def test_blind_hint_shows_digit_count_after_a_guess(self):
        game = start_game(self.client, "blind")
        response = guess(self.client, game, digits_not_in(game.number))
        self.assertContains(response, "<span>4 wrong</span>", html=False)


class InputAndLoginFixTests(TestCase):
    def setUp(self):
        self.client = logged_in_client()

    def test_bad_guess_input_is_rejected_without_using_a_try(self):
        game = start_game(self.client, "easy")
        bad_inputs = [
            {"input_cell0": "1", "input_cell1": "2", "input_cell2": "3"},  # missing cell
            {f"input_cell{i}": "12" for i in range(4)},
            {f"input_cell{i}": "" for i in range(4)},
            {f"input_cell{i}": "a" for i in range(4)},
            {f"input_cell{i}": "-" for i in range(4)},
        ]
        for data in bad_inputs:
            with self.subTest(data=data):
                response = self.client.post(f"/games/easy/{game.pk}/submit/", data)
                self.assertEqual(response.status_code, 400)
        game.refresh_from_db()
        self.assertEqual(game.number_of_tries, 0)

    def test_bad_2d_vertical_input_is_rejected(self):
        game = start_game(self.client, "2d")
        data = {f"input_cell{i}": "1" for i in range(4)}
        data.update({f"input_cell2_{i}": "x" for i in range(4)})
        self.assertEqual(self.client.post(f"/games/2d/{game.pk}/submit/", data).status_code, 400)

    def test_arabic_indic_digits_are_read_as_digits(self):
        game = start_game(self.client, "easy")
        arabic = "٠١٢٣٤٥٦٧٨٩"
        digits = digits_not_in(game.number)
        guess(self.client, game, "".join(arabic[int(d)] for d in digits))
        game.refresh_from_db()
        self.assertEqual(game.tries["try1"], digits)

    def test_login_with_email_any_case(self):
        for login in ["player1@example.com", "PLAYER1@Example.com"]:
            with self.subTest(login=login):
                client = Client()
                response = client.post("/login/done/", {"username": login, "password": PASSWORD})
                self.assertEqual(response.status_code, 302)
                self.assertEqual(int(client.session["_auth_user_id"]), User.objects.get(username="player1").pk)

    def test_login_with_email_and_wrong_password_fails(self):
        response = Client().post("/login/done/", {"username": "player1@example.com", "password": "nope"})
        self.assertContains(response, "incorrect")

    def test_login_with_missing_fields_shows_error(self):
        response = Client().post("/login/done/", {})
        self.assertContains(response, "incorrect")


class AnyLetterCaseTests(TestCase):
    def setUp(self):
        self.client = logged_in_client("Player1")

    def login(self, username, password=PASSWORD):
        client = Client()
        client.post("/login/done/", {"username": username, "password": password})
        return client.session.get("_auth_user_id")

    def test_login(self):
        pk = str(User.objects.get(username="Player1").pk)
        for username in ["Player1", "player1", "PLAYER1"]:
            with self.subTest(username=username):
                self.assertEqual(self.login(username), pk)
                self.assertIsNone(self.login(username, "wrong-password"))

    def test_signup_with_a_taken_name_or_email(self):
        self.assertContains(signup(Client(), "PLAYER1", "new@example.com"), "Username is already registered!")
        self.assertContains(signup(Client(), "someone", "PLAYER1@example.com"), "Email is already registered!")

    def test_two_old_accounts_that_differ_only_by_case_both_keep_working(self):
        other = User.objects.create_user("player1", "other@example.com", "An0ther-Password")
        self.assertEqual(self.login("player1", "An0ther-Password"), str(other.pk))
        self.assertEqual(self.login("Player1"), str(User.objects.get(username="Player1").pk))
        for username in ["player1", "Player1"]:
            for page in ["", "stats/", "achievements/", "followers/"]:
                with self.subTest(username=username, page=page):
                    self.assertEqual(self.client.get(f"/user/{username}/{page}").context["profile_user"].username, username)

    def test_password_reset(self):
        for typed in ["PLAYER1", "PLAYER1@EXAMPLE.COM"]:
            with self.subTest(typed=typed), mock.patch("play.views.generate_new_token_and_send_reset_email") as send:
                Client().post("/password_reset/", {"email_or_username": typed})
                self.assertEqual(send.call_args.args[0].username, "Player1")

    def test_links(self):
        for link in ["/Leaderboard/", "/LEADERBOARD", "/USER/PLAYER1/", "/user/player1/Stats/", "/User/player1/Achievements/", "/Games/EASY/"]:
            with self.subTest(link=link):
                self.assertEqual(self.client.get(link, follow=True).status_code, 200)
        for link in ["/user/nobody/", "/user//", "/Nothing/"]:
            with self.subTest(link=link):
                self.assertEqual(self.client.get(link).status_code, 404)

    def test_follow_and_remove(self):
        friend = logged_in_client("Friend")
        self.assertEqual(friend.post("/user/PLAYER1/follow/")["Location"], "/user/Player1/")
        self.assertEqual(Follow.objects.count(), 1)
        self.client.post("/user/friend/remove_follower/")
        self.assertEqual(Follow.objects.count(), 0)

    def test_guest_account_shows_no_badges_and_cannot_be_imitated(self):
        start_game(Client(), "easy")
        self.assertContains(signup(Client(), "anonymous"), "already registered")
        self.assertEqual(self.client.get("/user/anonymous/achievements/").context["rows"], [])


class FrontEndFixTests(TestCase):
    def test_page_markup(self):
        page = Client().get("/").content.decode()
        self.assertEqual(page.count("<html"), 1)
        self.assertIn("window.navigation?.addEventListener", page)

    def test_last_digit_cell_does_not_throw(self):
        client = logged_in_client()
        for mode in ["easy", "blind"]:
            with self.subTest(mode=mode):
                game = start_game(client, mode)
                page = client.get(f"/games/{mode}/{game.pk}/").content.decode()
                self.assertNotIn("this.nextElementSibling.focus()", page)
                self.assertIn("this.nextElementSibling?.focus()", page)


# ---------- theme ----------

class ThemeTests(TestCase):
    def test_theme_is_switched_in_the_browser(self):
        page = self.client.get("/").content.decode()
        self.assertIn("document.cookie = 'dark_mode=' + (this.checked ? 'dark' : 'light')", page)
        self.assertNotIn('id="nb-dark" checked', page)  # light by default: the switch is off
        self.assertEqual(self.client.get("/switch_theme/").status_code, 404)  # old unused server route

    def test_theme_cookie_sets_page_theme(self):
        self.client.cookies["dark_mode"] = "dark"
        page = self.client.get("/")
        self.assertContains(page, 'data-bs-theme="dark"')
        self.assertContains(page, 'id="nb-dark" checked')

    def test_colour_blind_cookie_marks_the_page(self):
        self.assertContains(self.client.get("/"), '<html lang="en" data-bs-theme="light">')
        self.client.cookies["colour_blind"] = "1"
        page = self.client.get("/")
        self.assertContains(page, '<html lang="en" data-bs-theme="light" data-cb>')
        self.assertContains(page, 'id="nb-cb" checked')


# ---------- stats ----------

class StatsPageTests(TestCase):
    def test_stats_per_mode_tries_and_dailies(self):
        user = User.objects.create_user("player1")
        past_game(user, tries=2, seconds=50)
        past_game(user, tries=2, seconds=30)
        past_game(user, tries=4)
        past_game(user, won=False, tries=7)
        past_game(user, mode="daily", tries=3, day=1)
        page = self.client.get("/user/player1/stats/").content.decode()
        self.assertIn("<td>4</td>\n                    <td>3</td>\n                    <td>75%</td>", page)  # easy
        self.assertIn("2 🎯 · 30s", page)  # best easy game: fewest tries, then fastest
        self.assertIn('<a href="?mode=easy#spread" class="active">', page)  # the mode with the most wins
        self.assertIn('style="width: max(100%, 1.8rem)">2</b>', page)  # two wins in 2 tries
        self.assertIn("(today): 3 wins in 4 games", page)  # the activity calendar
        self.assertIn(": 1 win in 1 game", page)  # yesterday's daily
        self.assertIn('class="active">daily', self.client.get("/user/player1/stats/?mode=daily").content.decode())
        self.assertContains(self.client.get("/user/nobody/stats/"), "", status_code=404)


# ---------- challenges, past dailies, claps ----------

class ChallengeTests(TestCase):
    def setUp(self):
        self.alice, self.bob = logged_in_client("alice"), logged_in_client("bobby")
        self.original = start_game(self.alice, "2d")
        guess(self.alice, self.original, wrong(self.original.number), wrong(self.original.number2))
        win(self.alice, self.original)

    def accept(self, client, game):
        response = client.get(f"/challenge/{game.pk}/")
        self.assertEqual(response.status_code, 302)
        return Game.objects.get(pk=int(response["Location"].rstrip("/").split("/")[-1]))

    def test_friend_gets_the_same_puzzle_once_and_it_counts_for_nothing(self):
        self.assertContains(self.alice.get(f"/games/2d/{self.original.pk}/"), f"/challenge/{self.original.pk}/")
        game = self.accept(self.bob, self.original)
        self.assertEqual((game.number, game.number2, game.pivot, game.user.username),
                         (self.original.number, self.original.number2, self.original.pivot, "bobby"))
        self.assertEqual(self.accept(self.bob, self.original), game)  # same game when the link is opened again
        self.assertContains(self.bob.get(f"/games/2d/{game.pk}/"), "A challenge")
        self.assertNotEqual(start_game(self.bob, "2d"), game)  # normal 2D play doesn't resume the challenge

        response = win(self.bob, Game.objects.get(pk=game.pk))
        self.assertContains(response, "See how you did vs alice")
        self.assertContains(self.alice.get(f"/games/2d/{self.original.pk}/"), "Challenge a friend · 1 played")
        board = self.bob.get(f"/challenge/{game.pk}/results/").content.decode()
        self.assertLess(board.index("bobby</a>"), board.index("alice</a>"))  # 1 try beats 2
        bob = User.objects.get(username="bobby")
        self.assertFalse(Streak.objects.filter(user=bob).exists())
        self.assertFalse(Leaderboard.objects.filter(user=bob).exists())
        self.assertFalse(Achievement.objects.filter(user=bob).exists())

    def test_history(self):
        def history(client, name, page="challenges/"):
            return client.get(f"/user/{name}/{page}").context["challenges"]

        self.assertContains(self.alice.get("/user/alice/challenges/"), "No challenges yet")  # her game alone isn't one
        win(self.bob, self.accept(self.bob, self.original))
        carol = logged_in_client("carol")
        playing = self.accept(carol, self.original)
        second = start_game(self.alice, "easy")
        win(self.alice, second)
        self.accept(self.bob, second)

        self.assertEqual([c["original"] for c in history(self.alice, "alice")], [second, self.original])  # latest first
        self.assertEqual([(c["place"], c["players"]) for c in history(self.alice, "alice")], [(1, 2), (2, 3)])
        self.assertEqual([u.username for u in history(self.bob, "bobby")[1]["others"]], ["alice", "carol"])
        self.assertEqual(len(history(self.bob, "bobby", "")), 2)  # and on the profile
        self.assertContains(carol.get("/user/carol/challenges/"), "Playing")
        self.assertEqual(Client().get("/user/alice/challenges/").status_code, 200)

        Game.objects.filter(pk=playing.pk).update(expire_date=timezone.now().date() - datetime.timedelta(days=1))
        page = carol.get("/user/carol/challenges/")
        self.assertContains(page, "Lost")
        self.assertNotContains(page, "Playing")

        self.assertEqual([c["won"] for c in history(self.alice, "alice")], [False, False])  # first, but bob is still playing
        Game.objects.filter(user__username="bobby", game_completed=False).update(expire_date=timezone.now().date() - datetime.timedelta(days=1))
        self.assertEqual([c["won"] for c in history(self.alice, "alice")], [True, False])

    def test_history_takes_the_same_queries_however_long_it_is(self):
        def queries():
            with CaptureQueriesContext(connection) as found:
                self.alice.get("/user/alice/challenges/")
            return len(found)

        self.accept(self.bob, self.original)
        one = queries()
        for n in range(3):
            game = start_game(self.alice, "easy")
            win(self.alice, game)
            self.accept(self.bob, game)
        self.accept(logged_in_client("carol"), self.original)
        self.assertEqual(queries(), one)

    def test_links_lead_to_the_first_player_and_need_a_login(self):
        game = self.accept(self.bob, self.original)
        win(self.bob, Game.objects.get(pk=game.pk))
        carol = logged_in_client("carol")
        self.assertEqual(Challenge.objects.get(game=self.accept(carol, game)).original, self.original)
        self.assertEqual(self.accept(self.alice, self.original), self.original)  # your own puzzle: back to it
        self.assertTrue(Client().get(f"/challenge/{self.original.pk}/")["Location"].startswith("/login/"))
        unfinished = start_game(self.alice, "easy")
        self.assertEqual(self.bob.get(f"/challenge/{unfinished.pk}/").status_code, 404)
        daily = start_game(self.alice, "daily")
        win(self.alice, daily)
        self.assertEqual(self.bob.get(f"/challenge/{daily.pk}/").status_code, 404)


class PastDailyTests(TestCase):
    def setUp(self):
        self.client = logged_in_client()
        self.day = timezone.now().date() - datetime.timedelta(days=3)

    def test_play_a_past_daily_once_for_fun(self):
        page = self.client.get("/daily/archive/").content.decode()
        self.assertEqual(page.count("<small>▶ Play"), 30)
        response = self.client.get(f"/daily/{self.day}/")
        game = Game.objects.get(pk=int(response["Location"].rstrip("/").split("/")[-1]))
        self.assertEqual((game.game_mode, game.number), ("past", original_daily_number(self.day)))
        self.assertContains(self.client.get(f"/games/past/{game.pk}/"), "replayed just for fun")
        win(self.client, game)
        self.assertEqual(self.client.get(f"/daily/{self.day}/")["Location"], f"/games/past/{game.pk}/")
        self.assertIn("✓ 1 🎯", self.client.get("/daily/archive/").content.decode())

        user = User.objects.get(username="player1")
        self.assertFalse(Streak.objects.filter(user=user).exists())
        self.assertFalse(Achievement.objects.filter(user=user).exists())
        self.assertNotContains(self.client.get("/user/player1/stats/"), ">past<")
        self.assertEqual(self.client.get("/user/player1/").context["player_stats"]["games_played"], 0)

    def test_only_the_last_30_days(self):
        today = timezone.now().date()
        self.assertEqual(self.client.get(f"/daily/{today}/").status_code, 404)
        self.assertEqual(self.client.get(f"/daily/{today - datetime.timedelta(days=31)}/").status_code, 404)
        self.assertTrue(Client().get("/daily/archive/")["Location"].startswith("/login/"))
        self.assertEqual(self.client.get("/daily/2026-99-99/").status_code, 404)


class ClapTests(TestCase):
    def setUp(self):
        self.alice, self.bob = logged_in_client("alice"), logged_in_client("bobby")
        self.alice.post("/user/bobby/follow/")
        self.game = start_game(self.bob, "easy")
        win(self.bob, self.game)

    def clap(self, client, **target):
        return client.post("/feed/clap/", target)

    def test_new_reactions_come_first_and_are_marked_once(self):
        def rows():
            return [(i["clap"], [f"{r.emoji} {r.user.username}" for r in i["new"]]) for i in self.bob.get("/feed/").context["items"]]

        second = start_game(self.bob, "medium")
        win(self.bob, second)
        carol = logged_in_client("carol")
        self.clap(self.alice, game=second.pk)
        self.bob.get("/feed/")
        Game.objects.filter(pk=self.game.pk).update(date=timezone.now().date() - datetime.timedelta(days=40))  # shown however old
        self.clap(self.alice, game=self.game.pk)
        self.clap(carol, game=self.game.pk, emoji="🔥")
        badge = Achievement.objects.filter(user__username="bobby").first()
        self.clap(carol, achievement=badge.pk)

        self.assertEqual(rows(), [(("achievement", badge.pk), ["👏 carol"]),
                                  (("game", self.game.pk), ["👏 alice", "🔥 carol"]), (("game", second.pk), [])])
        self.assertTrue(all(not new for _, new in rows()))  # seen now
        self.assertNotContains(self.bob.get("/feed/"), "nb-fresh")

    def test_clap_a_game_and_a_badge_then_take_it_back(self):
        self.assertContains(self.alice.get("/feed/"), 'hx-post="/feed/clap/"')
        self.assertContains(self.clap(self.alice, game=self.game.pk), "👏 1")
        badge = Achievement.objects.filter(user__username="bobby").first()
        self.assertContains(self.clap(self.alice, achievement=badge.pk), "👏 1")
        self.assertEqual(Reaction.objects.count(), 2)
        self.assertContains(self.bob.get("/feed/"), 'title="alice">👏 1')  # bobby sees his cheered items
        self.assertNotContains(self.clap(self.alice, game=self.game.pk), "👏 1")  # clapping again takes it back
        self.assertEqual(Reaction.objects.count(), 1)

    def test_pick_another_emoji_and_the_owner_gets_a_dot(self):
        self.assertContains(self.alice.get("/feed/"), 'class="dropdown-menu dropdown-menu-end nb-picker"')
        self.clap(self.alice, game=self.game.pk, emoji="🔥")
        self.assertContains(self.clap(logged_in_client("carol"), game=self.game.pk, emoji="🔥"), "🔥 2")
        self.assertContains(self.clap(self.alice, game=self.game.pk, emoji="🤯"), "🤯 1")  # switching replaces hers
        self.assertEqual(Reaction.objects.count(), 2)
        self.assertEqual(self.clap(self.alice, game=self.game.pk, emoji="💩").status_code, 400)
        self.assertContains(self.bob.get("/play/"), 'title="New reactions">2<')
        self.assertContains(self.bob.get("/play/"), 'class="nb-ping"')
        self.bob.get("/feed/")  # seen
        self.assertNotContains(self.bob.get("/play/"), "New reactions")
        self.assertContains(self.alice.get("/challenge/%d/results/" % self.game.pk), "Take the challenge")

    def test_no_clapping_for_yourself_or_unfinished_games(self):
        self.assertEqual(self.clap(self.bob, game=self.game.pk).status_code, 403)
        unfinished = start_game(self.bob, "medium")
        self.assertEqual(self.clap(self.alice, game=unfinished.pk).status_code, 404)
        self.assertEqual(self.clap(self.alice, game="x").status_code, 400)
        self.assertEqual(Client().post("/feed/clap/", {"game": self.game.pk}).status_code, 302)
        self.assertEqual(Reaction.objects.count(), 0)


# ---------- logging ----------

class LogRedactionTests(TestCase):
    def test_redact_url(self):
        self.assertEqual(redact_url("/password_reset/submit/?token=abc&x=1"),
                         "/password_reset/submit/?token=[REDACTED]&x=1")

    def test_nothing_secret_is_sent_to_new_relic(self):
        sent = []
        handler = NewRelicLogHandler(api_key="k", log_api_url="http://newrelic.invalid", background=False)
        handler.setFormatter(logging.Formatter("{asctime} {levelname} {message}", style="{"))
        logger = logging.getLogger("django")
        logger.addHandler(handler)
        self.addCleanup(logger.removeHandler, handler)

        def fake_post(url, headers=None, data=None, **kwargs):
            # requests.post is shared: New Relic log shipping and Mailjet both come through here
            if "newrelic" in url:
                sent.append(gzip.decompress(data).decode())
                return mock.Mock(status_code=202)
            return mock.Mock(status_code=200, json=lambda: {})

        with mock.patch("requests.post", side_effect=fake_post), mock.patch("requests.Session.post", side_effect=fake_post):
            client = logged_in_client()
            client.post("/account/edit/", {"firstname": "P", "email": "new-address@example.com", "current_password": PASSWORD,
                                           "new_password": "Typed-New-1"}, headers={"x-vercel-oidc-token": "vercel-secret"})
            client.post("/account/edit/", {"email": "other@example.com", "current_password": "Wrong-Guess-1"})
            Client().post("/login/done/", {"username": "new-address@example.com", "password": "Typed-New-1"})
            client.post("/login/done/", {"username": "player1", "password": PASSWORD})
            Client().post("/password_reset/", {"email_or_username": "player1"})
            token = ResetPassword.objects.get().token
            client.get(f"/password_reset/submit/?token={token}")
            client.post(f"/password_reset/done/?token={token}", {"password": "N3w-Pa55word!!", "password2": "N3w-Pa55word!!"})

        everything = "\n".join(sent)
        self.assertTrue(sent)
        self.assertIn("[REDACTED]", everything)
        self.assertNotIn(PASSWORD, everything)
        self.assertNotIn("N3w-Pa55word!!", everything)
        self.assertNotIn(token, everything)
        for secret in ("Typed-New-1", "Wrong-Guess-1", "vercel-secret", "new-address@example.com", "other@example.com"):
            self.assertNotIn(secret, everything)
        for session in Session.objects.all():
            self.assertNotIn(session.session_key, everything)


BROWSER = "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 Chrome/159.0.0.0 Mobile Safari/537.36"


@contextmanager
def new_relic():
    """Yields a list that fills with the log lines sent to New Relic."""
    lines = []
    handler = NewRelicLogHandler(api_key="k", log_api_url="http://newrelic.invalid", background=False)
    handler.setFormatter(logging.Formatter("{asctime} {levelname} {message}", style="{"))

    def fake_post(url, headers=None, data=None, timeout=None, **kwargs):
        if "newrelic" in url:
            assert timeout, "a hanging New Relic must not hang the site"
            lines.extend(json.loads(gzip.decompress(data)))
            return mock.Mock(status_code=202)
        return mock.Mock(status_code=200)

    logging.getLogger("django").addHandler(handler)
    try:
        with mock.patch("requests.post", side_effect=fake_post), mock.patch("requests.Session.post", side_effect=fake_post):
            yield lines
    finally:
        logging.getLogger("django").removeHandler(handler)


class BackgroundLogTests(TestCase):
    def test_a_slow_new_relic_never_slows_a_page(self):
        sent, gate = [], threading.Event()

        def slow_post(url, data=None, timeout=None, **kwargs):
            gate.wait(5)  # New Relic answers only once the test lets it
            sent.append(json.loads(gzip.decompress(data)))
            return mock.Mock(status_code=202)

        handler = NewRelicLogHandler(api_key="k", log_api_url="http://newrelic.invalid")
        handler.setFormatter(logging.Formatter("{asctime} {levelname} {message}", style="{"))
        logging.getLogger("django").addHandler(handler)
        self.addCleanup(logging.getLogger("django").removeHandler, handler)
        with mock.patch("requests.Session.post", side_effect=slow_post):
            started = time.monotonic()
            for path in ("/", "/leaderboard/", "/about/"):
                self.assertEqual(Client().get(path).status_code, 200)
            self.assertLess(time.monotonic() - started, 2.5)  # each page waited at most .3s for New Relic, not 5s
            gate.set()
            handler.flush()
        lines = [line for batch in sent for line in batch]
        self.assertEqual(sorted(line["msg"].split("'")[1] for line in lines), ["GET /", "GET /about/", "GET /leaderboard/"])
        self.assertLess(len(sent), 3)  # the lines that piled up went out together


class StatsLogTests(TestCase):
    def browser(self, **headers):
        return Client(headers={"user-agent": BROWSER, "x-forwarded-for": "1.2.3.4, 5.6.7.8", "x-vercel-ip-country": "LB", "host": "localhost", **headers})

    def events(self, lines, name=None):
        return [line for line in lines if "event" in line and name in (None, line["event"])]

    def test_every_line_says_who(self):
        with mock.patch.dict("os.environ", VERCEL_ENV="production"), new_relic() as lines:
            client = self.browser()
            signup(client, "player1")
            client.get("/nothing-here/")
            client.post("/login/done/", {"username": "player1", "password": "wrong"})
        self.assertGreater(len(lines), 4)
        for line in lines:
            self.assertEqual((line["client_ip"], line["country"], line["device"], line["bot"]), ("1.2.3.4", "LB", "phone", False))
            self.assertEqual(line["visitor"], client.cookies["visitor"].value)
            self.assertEqual(line["site"], "production")
        joined, = self.events(lines, "signup")
        self.assertEqual((joined["username"], joined["user_id"]), ("player1", User.objects.get(username="player1").pk))
        self.assertEqual(len(self.events(lines, "login_failed")), 1)

    def test_pages_opened(self):
        client = self.browser()
        with new_relic() as lines:
            for path in ("/", "/signup/", "/health/", "/nothing-here/", "/games/easy/"):
                client.get(path)
            self.assertEqual(self.events(lines), [])
            client.get("/play/", headers={"referer": "http://localhost/"})
            client.get("/leaderboard/", headers={"referer": "https://www.google.com/"})
            client.get("/leaderboard/", headers={"hx-request": "true"})
            opened = self.events(lines)
        self.assertEqual([(e["event"], e["page"], e["from_page"], e["from_site"]) for e in opened],
                         [("page_opened", "play", "index", None), ("page_opened", "leaderboard", None, "www.google.com")])

    def test_bots_are_marked_and_get_no_cookie(self):
        for agent in ("", "curl/8", "Mozilla/5.0 (compatible; AhrefsBot/7.0; +http://ahrefs.com/robot/)"):
            client = self.browser(**{"user-agent": agent})
            with new_relic() as lines:
                client.get("/play/")
            self.assertTrue(all(line["bot"] for line in lines))
            self.assertEqual(self.events(lines), [])
            self.assertNotIn("visitor", client.cookies)

    def test_a_visitor_keeps_their_id(self):
        client = self.browser()
        client.get("/play/")
        first = client.cookies["visitor"].value
        client.get("/play/")
        self.assertEqual(client.cookies["visitor"].value, first)
        client.cookies["visitor"] = "made-up"
        client.get("/play/")
        self.assertRegex(client.cookies["visitor"].value, "^[0-9a-f]{32}$")

    def test_a_game_from_first_guess_to_win(self):
        client = self.browser()
        signup(client, "player1")
        game = start_game(client, "easy")
        with new_relic() as lines:
            for number in (game.number[::-1], game.number):
                client.post(f"/games/easy/{game.pk}/submit/", {f"input_cell{i}": d for i, d in enumerate(number)})
        started, = self.events(lines, "game_started")
        finished, = self.events(lines, "game_finished")
        self.assertEqual((started["mode"], started["tries"], started["game"]), ("easy", 1, game.pk))
        self.assertEqual((finished["won"], finished["tries"], finished["player"], finished["challenge"]), (True, 2, "player1", False))
        self.assertEqual(self.events(lines, "streak_started")[0]["streak"], 1)

    def test_social_events(self):
        signup(self.browser(), "player1")
        client = self.browser()
        signup(client, "player2")
        with new_relic() as lines:
            client.post("/user/player1/follow/")
            client.post("/user/player1/follow/")  # unfollow
            self.assertEqual(client.get("/challenge/1/shared/").status_code, 204)
        self.assertEqual([e["event"] for e in self.events(lines)], ["followed", "challenge_shared"])


# ---------- the owner's stats page ----------

def browser(**headers):
    return Client(headers={"user-agent": BROWSER, "x-vercel-ip-country": "LB", "host": "localhost", **headers})


def report(client, path="/", referrer="", opened="1", origin="http://localhost"):
    """What an open page sends by itself."""
    return client.post("/seen/", {"path": path, "referrer": referrer, "opened": opened}, headers={"origin": origin} if origin else {})


def visit(client, path="/", **kwargs):
    client.get(path)
    return report(client, path, **kwargs)


class OwnerPageTests(TestCase):
    def setUp(self):
        self.owner = logged_in_client("boss")
        patcher = self.settings(OWNER_IDS=[User.objects.get(username="boss").pk])
        patcher.enable()
        self.addCleanup(patcher.disable)

    def test_owner_sees_every_tab_and_filter(self):
        visit(browser(), referrer="https://www.google.com/search")
        for query in ("", "?tab=overview", "?tab=users", "?tab=users&who=guests&status=active&sort=newest&show=20", "?tab=traffic&audience=user&days=90",
                      "?tab=bots&days=7", "?tab=nonsense&days=x&show=-1", "?tab=users&show=\u0663"):
            response = self.owner.get("/stats/" + query)
            self.assertEqual(response.status_code, 200, query)
            self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(len(json.loads(self.owner.get("/stats/map/").content)["paths"]), 174)
        self.assertNotContains(self.owner.get("/stats/", headers={"hx-request": "true"}), "<html")

    def test_everyone_else_gets_the_404_of_an_unknown_address(self):
        for name, client in (("guest", browser()), ("other player", logged_in_client("someone"))):
            for path in ("/stats/", "/stats", "/STATS/", "/stats/map/", "/stats/?tab=users"):
                unknown, refused = client.get("/no-such/"), client.get(path)
                self.assertEqual((refused.status_code, refused.content), (404, unknown.content), (name, path))
                self.assertEqual(refused.headers, unknown.headers, (name, path))
        for page in ("/", "/robots.txt", "/play/"):
            self.assertNotIn(b'"/stats', browser().get(page).content)

    def test_any_doubt_means_no(self):
        User.objects.filter(username="boss").update(is_active=False)
        self.assertEqual(self.owner.get("/stats/").status_code, 404)
        User.objects.filter(username="boss").update(is_active=True)
        self.assertEqual(self.owner.get("/stats/").status_code, 200)
        with self.settings(OWNER_IDS=None):
            self.assertEqual(self.owner.get("/stats/").status_code, 404)

    def test_the_page_checks_again_by_itself(self):
        for view in (owner_stats.stats_page, owner_stats.stats_map):
            request = RequestFactory().get("/stats/")
            request.user = User.objects.create_user(view.__name__)
            with self.assertRaises(Http404):
                view(request)

    def overview(self):
        context = self.owner.get("/stats/").context
        return {t["name"]: t["n"] for t in context["tiles"]}, {s["key"]: s["n"] for s in context["statuses"]}

    def test_active_means_played_or_changed_something(self):
        client = browser()
        signup(client, "player1")
        visit(client)
        tiles, statuses = self.overview()
        self.assertEqual((tiles["Online now"], tiles["Active"], statuses["joined"]), (1, 0, 1))  # opening the site isn't enough
        game = start_game(client, "easy")
        client.post(f"/games/easy/{game.pk}/forfeit/")
        self.assertEqual(self.overview()[0]["Active"], 0)  # nor is giving up without a guess
        client.post("/account/avatar/", {"starter": "1"})
        tiles, statuses = self.overview()
        self.assertEqual((tiles["Active"], statuses["active"]), (1, 1))

    def test_accounts_that_never_did_anything_are_potential_bots(self):
        User.objects.create_user("ghost")
        old = User.objects.create_user("old", date_joined=timezone.now() - datetime.timedelta(days=50))
        past_game(old, day=40)
        self.assertEqual(self.overview()[0]["Members"], 1)  # "boss" has not been seen in a browser either
        self.assertEqual([p.name for p in self.owner.get("/stats/?tab=bots").context["people"]], ["ghost", "boss"])
        people = self.owner.get("/stats/?tab=users").context["people"]
        self.assertEqual([(p.name, p.status) for p in people], [("old", "stopped")])

    def test_guests_are_told_apart_and_become_members(self):
        one, two = browser(), browser()
        for client in (one, two):
            visit(client, referrer="https://www.google.com/")
            win(client, start_game(client, "easy"))
        guests = self.owner.get("/stats/?tab=users&who=guests").context["people"]
        self.assertEqual([(p.played, p.origin.source, p.origin.country, dict(p.actions)) for p in guests],
                         [(True, "google.com", "LB", {"game_started": 1, "game_finished": 1})] * 2)
        signup(one, "newbie")
        people = {p.name: p for p in self.owner.get("/stats/?tab=users").context["people"]}
        self.assertEqual(len(people), 2)
        self.assertEqual((people["newbie"].origin.source, people["newbie"].played), ("google.com", True))
        two.post("/login/done/", {"username": "newbie", "password": PASSWORD})  # that guest was them too
        self.assertEqual([p.name for p in self.owner.get("/stats/?tab=users").context["people"]], ["newbie"])

    def test_steps_and_coming_back(self):
        client = browser()
        signup(client, "player1")
        visit(client, "/leaderboard/")
        context = self.owner.get("/stats/").context
        self.assertEqual(([s["n"] for s in context["steps"]], context["stops"][0]["name"]), ([1, 0, 0], "leaderboard"))
        win(client, start_game(client, "easy"))
        User.objects.filter(username="player1").update(date_joined=timezone.now() - datetime.timedelta(days=3))
        context = self.owner.get("/stats/").context
        self.assertEqual(([s["n"] for s in context["steps"]], context["stops"]), ([1, 1, 1], []))


class TrackingTests(TestCase):
    def setUp(self):
        tracking.hits.clear()

    def visits(self, audience, kind="country"):
        return dict(TrafficCount.objects.filter(audience=audience, kind=kind).values_list("value", "visits"))

    def test_a_browser_counts_once_a_day_signed_out_and_once_signed_in(self):
        client = browser()
        for path in ("/leaderboard/", "/", "/play/"):
            visit(client, path, referrer="https://www.google.com/x?q=1")
        self.assertEqual((self.visits("visitor"), self.visits("all")), ({"LB": 1}, {"LB": 1}))
        self.assertEqual((self.visits("visitor", "source"), self.visits("visitor", "page"), self.visits("visitor", "device")),
                         ({"google.com": 1}, {"leaderboard": 1}, {"phone": 1}))
        signup(client)
        for _ in range(2):
            visit(client)
        self.assertEqual((self.visits("visitor"), self.visits("user"), self.visits("all")), ({"LB": 1}, {"LB": 1}, {"LB": 2}))

    def test_bots_only_count_in_the_total(self):
        crawler = browser(**{"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1)"})
        script = browser()  # looks like a browser, but never reports back
        for client in (crawler, script):
            client.get("/")
            client.get("/no-such/")
            client.get("/health/")
        visit(crawler)
        self.assertEqual((self.visits("all"), self.visits("visitor")), ({"LB": 3}, {}))
        self.assertEqual(ActivityDay.objects.count(), 0)

    def test_reports_from_elsewhere_are_ignored(self):
        client = browser()
        client.get("/")
        for origin in (None, "https://evil.example", "null"):
            self.assertEqual(report(client, origin=origin).status_code, 204)
        report(browser())  # no browser id: it never opened a page
        self.assertEqual((ActivityDay.objects.count(), self.visits("visitor")), (0, {}))
        self.assertEqual(client.get("/seen/").status_code, 405)

    def test_limits(self):
        for i in range(tracking.MAX_PER_MINUTE + 5):
            visit(browser(**{"x-forwarded-for": "9.9.9.9"}), referrer=f"https://site{i}.example/")
        self.assertEqual(self.visits("visitor"), {"LB": tracking.MAX_PER_MINUTE})
        sources = self.visits("visitor", "source")
        self.assertEqual((len(sources), sources["other"]), (tracking.MAX_VALUES + 1, tracking.MAX_PER_MINUTE - tracking.MAX_VALUES))

    def test_country_and_ip_come_from_cloudflare(self):
        """Behind Cloudflare, Vercel only sees Cloudflare's own server."""
        for i in range(tracking.MAX_PER_MINUTE + 5):  # different people behind one Cloudflare server
            visit(browser(**{"x-vercel-ip-country": "FR", "x-forwarded-for": "9.9.9.9", "cf-ipcountry": "PS", "cf-connecting-ip": f"1.1.1.{i}"}))
        self.assertEqual(self.visits("visitor"), {"PS": tracking.MAX_PER_MINUTE + 5})
        visit(browser(**{"x-vercel-ip-country": "FR", "cf-ipcountry": "XX"}))
        self.assertEqual(self.visits("visitor")["unknown"], 1)

    def test_a_missing_country_is_filled_in_later(self):
        client = browser()
        visit(client)
        SignupSource.objects.update(country="")
        report(client, opened="")
        self.assertEqual(SignupSource.objects.get().country, "")
        report(client)
        self.assertEqual(SignupSource.objects.get().country, "LB")

    def test_last_seen_is_saved_every_two_minutes(self):
        client = browser()
        visit(client)
        row = ActivityDay.objects.get()
        report(client, opened="")
        self.assertEqual(ActivityDay.objects.get().last_seen, row.last_seen)
        ActivityDay.objects.update(last_seen=row.last_seen - datetime.timedelta(minutes=3))
        report(client, opened="")
        self.assertGreaterEqual(ActivityDay.objects.get().last_seen, row.last_seen)

    def test_members_games_are_not_saved_twice(self):
        client = browser()
        signup(client)
        win(client, start_game(client, "easy"))
        self.assertFalse(UserAction.objects.exists())
        for _ in range(2):
            client.post("/account/avatar/", {"starter": "1"})
        self.assertEqual(list(UserAction.objects.values_list("action", "count")), [("avatar_saved", 2)])

    def test_a_failed_save_breaks_nothing(self):
        def broken(*args, **kwargs):
            with connection.cursor() as cursor:
                cursor.execute("SELECT * FROM no_such_table")

        client = browser()
        with mock.patch.object(tracking, "count_visit", broken), mock.patch.object(ActivityDay.objects, "get_or_create", broken), \
                mock.patch.object(UserAction.objects, "create", broken), self.assertLogs("django", "ERROR") as logs:
            self.assertEqual(client.get("/").status_code, 200)
            self.assertEqual(report(client).status_code, 204)
            game = start_game(client, "easy")
            self.assertEqual(win(client, game).status_code, 200)
        game.refresh_from_db()
        self.assertTrue(game.game_won)
        self.assertGreaterEqual(sum("Stats not saved" in line for line in logs.output), 4)


# ---------- seasonal and holiday events ----------
D = datetime.date


def running(key, phase="during", year="2026"):
    """events.current() as if only `key` ran today."""
    today = timezone.now().date()
    return [{"key": key, "phase": phase, "start": today, "end": today, "year": year, "spans": [(today, today)]}]


class EventCalendarTests(TestCase):
    def setUp(self):
        events.periods.cache_clear()  # the birthday comes from the first game, so start each test fresh
        patcher = mock.patch.object(events, "first_day", return_value=D(2024, 5, 1))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(events.periods.cache_clear)

    def test_moving_dates(self):
        self.assertEqual(events.easter(2027), D(2027, 3, 28))
        self.assertEqual(events.easter(2027, orthodox=True), D(2027, 5, 2))
        self.assertEqual(events.easter(2025), events.easter(2025, orthodox=True))  # 2025: both on Apr 20
        spans = {k: (s, e) for k, s, e in events.periods(2027) if s.year == 2027}
        self.assertEqual(spans["ramadan"], (D(2027, 2, 8), D(2027, 3, 8)))
        self.assertEqual(spans["eidfitr"], (D(2027, 3, 9), D(2027, 3, 11)))
        self.assertEqual(spans["eidadha"], (D(2027, 5, 16), D(2027, 5, 19)))
        self.assertEqual(spans["lunar"], (D(2027, 2, 6), D(2027, 2, 12)))
        self.assertEqual(spans["hanukkah"], (D(2027, 12, 25), D(2028, 1, 1)))
        self.assertIn(("birthday", D(2027, 5, 1), D(2027, 5, 7)), events.periods(2027))
        self.assertEqual(spans["christmas"], (D(2027, 12, 24), D(2028, 1, 7)))

    def test_what_runs_when(self):
        keys = lambda day: [(e["key"], e["phase"]) for e in events.current(day)]
        self.assertEqual(keys(D(2026, 12, 15)), [("christmas", "before")])  # a major holiday: countdown
        self.assertEqual(keys(D(2026, 10, 5)), [("autumn", "during")])  # a season: its first two weeks only
        self.assertEqual(keys(D(2026, 10, 6)), [])
        self.assertEqual(keys(D(2027, 11, 23)), [("fibonacci", "during")])
        self.assertEqual(keys(D(2027, 2, 13))[:2], [("valentine", "during"), ("ramadan", "during")])  # the shorter one first
        self.assertEqual(keys(D(2027, 3, 12)), [("eidfitr", "after")])  # Easter and Ramadan: no countdown, no week after
        self.assertEqual(keys(D(2027, 3, 27)), [("easter", "during"), ("spring", "during")])  # holidays before seasons
        self.assertEqual(keys(D(2026, 12, 25))[:2], [("christmas", "during")])
        self.assertEqual(keys(D(2027, 11, 26)), [("winter", "during")])
        self.assertEqual(keys(D(2027, 12, 9)), [("winter", "during")])  # its last day: the Christmas countdown starts tomorrow
        self.assertEqual(keys(D(2027, 12, 10)), [("christmas", "before")])
        self.assertIn(("christmas", "after"), keys(D(2027, 1, 10)))
        self.assertNotIn("pi", [k for k, _ in keys(D(2027, 3, 1))])  # one-day events get no countdown
        easter = [e for e in events.current(D(2027, 4, 30)) if e["key"] == "easter"][0]
        self.assertEqual(easter["phase"], "during")
        self.assertEqual(len(easter["spans"]), 2)  # Western and Orthodox Easter count toward one challenge
        self.assertEqual(easter["year"], "2027")
        self.assertEqual(events.current(D(2026, 12, 31))[0]["year"], "2027")  # New Year counts for the year it opens


class EventChallengeTests(TestCase):
    def setUp(self):
        self.client = logged_in_client()
        self.user = User.objects.get(username="player1")

    def test_winning_during_an_event_earns_its_badge_and_item(self):
        for _ in range(4):
            past_game(self.user)
        past_game(self.user, mode="past")  # past dailies don't count
        with mock.patch.object(events, "current", return_value=running("christmas")):
            response = win(self.client, start_game(self.client, "easy"))
            self.assertContains(response, "Ho Ho Ho")  # in the new-badge toast
            self.assertContains(response, "Unlocked: Santa hat!")
            found, _ = achievements.evaluate(self.user)
            self.assertIn(("ev_christmas", "2026"), found)
            self.assertIn(("ev_christmas", "any"), found)
            self.assertEqual(Achievement.objects.filter(user=self.user, code__startswith="ev_").count(), 1)  # "any" is never saved
            self.assertIsNotNone(avatars.clean({"hat": "ev_santa"}, found))
            win(self.client, start_game(self.client, "easy"))  # a second win doesn't award again
            self.assertEqual(Achievement.objects.filter(user=self.user, code="ev_christmas").count(), 1)
        for page in (f"/user/player1/", "/feed/", "/user/player1/achievements/"):
            self.assertEqual(self.client.get(page).status_code, 200, page)
        self.assertRedirects(self.client.get("/user/player1/achievements/ev_christmas/"), "/user/player1/achievements/")

    def test_a_database_error_in_the_award_keeps_the_win(self):
        def broken(user, event):
            Achievement.objects.create(user=user, code=None, tier="x")

        with mock.patch.object(events, "current", return_value=running("christmas")), mock.patch.object(events, "progress", broken), \
                mock.patch.object(events, "won", return_value=[]), self.assertLogs("django", "ERROR"):
            game = start_game(self.client, "easy")
            self.assertEqual(win(self.client, game).status_code, 200)
        game.refresh_from_db()
        self.assertTrue(game.game_won)
        self.assertEqual(Streak.objects.get(user=self.user).streak, 1)

    def test_progress_line_after_a_win_and_nothing_once_it_ended(self):
        with mock.patch.object(events, "current", return_value=running("winter")):
            self.assertContains(win(self.client, start_game(self.client, "easy")), "1/10")
        with mock.patch.object(events, "current", return_value=running("winter", "after")):
            self.assertNotContains(win(self.client, start_game(self.client, "easy")), "th-after")
            self.assertFalse(Achievement.objects.filter(code__startswith="ev_").exists())

    def test_event_items_are_hidden_until_their_event_runs(self):
        with mock.patch.object(events, "current", return_value=[]):
            self.assertNotContains(self.client.get("/account/avatar/?tab=hat"), "Santa hat")
        with mock.patch.object(events, "current", return_value=running("christmas")):
            self.assertContains(self.client.get("/account/avatar/?tab=hat"), "Santa hat")

    def test_page_data_and_switches(self):
        with mock.patch.object(events, "current", return_value=running("winter")):
            rows = json.loads(re.search(r'id="nb-events"[^>]*>(.*?)</script>', self.client.get("/").content.decode()).group(1))
            self.assertEqual((rows[0]["key"], rows[0]["have"], rows[0]["need"]), ("winter", 0, 10))
            self.assertNotIn("have", json.loads(re.search(r'id="nb-events"[^>]*>(.*?)</script>',
                                                          self.client.get("/leaderboard/").content.decode()).group(1))[0])
            self.client.cookies["no_themes"] = "1"
            self.assertContains(self.client.get("/"), 'id="nb-events" type="application/json">[]<')
            self.assertNotContains(win(self.client, start_game(self.client, "easy")), "th-after")

    def test_friend_day_counts_a_mutual_follower(self):
        friend = User.objects.create_user("pal", "pal@example.com", PASSWORD)
        Follow.objects.create(follower=self.user, following=friend)
        Follow.objects.create(follower=friend, following=self.user)
        event = running("valentine")[0]
        past_game(self.user)
        self.assertEqual(events.progress(self.user, event), (0, 1))
        past_game(friend)
        self.assertEqual(events.progress(self.user, event), (1, 1))
