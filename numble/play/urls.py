from django.urls import path, re_path
from django.contrib.auth import views as auth_views

from . import tracking, views

app_name = "play"

urlpatterns = [

    # --- Home ---

    path("", views.index, name="index"),
    path("about/", views.about_view, name="about_view"),
    path("health/", views.health_view, name="health_view"),
    path("seen/", tracking.seen_view, name="seen_view"),

    # path("test_view/", views.test_view, name="test_view"),

    # --- User paths ---

    # path("user/", views.user, name="user"), 
    re_path(r"^user/(?P<username>[a-zA-Z0-9\.\_]*)/$", views.user_profile, name="user_profile"),
    re_path(r"^user/(?P<username>[a-zA-Z0-9\.\_]*)/follow/$", views.follow_view, name="follow_view"),
    re_path(r"^user/(?P<username>[a-zA-Z0-9\.\_]*)/remove_follower/$", views.remove_follower_view, name="remove_follower_view"),
    re_path(r"^user/(?P<username>[a-zA-Z0-9\.\_]*)/followers/$", views.follow_list_view, {"followers": True}, name="followers_view"),
    re_path(r"^user/(?P<username>[a-zA-Z0-9\.\_]*)/following/$", views.follow_list_view, {"followers": False}, name="following_view"),
    re_path(r"^user/(?P<username>[a-zA-Z0-9\.\_]*)/achievements/$", views.achievements_view, name="achievements_view"),
    re_path(r"^user/(?P<username>[a-zA-Z0-9\.\_]*)/achievements/(?P<code>[a-z0-9_]+)/$", views.achievement_view, name="achievement_view"),
    re_path(r"^user/(?P<username>[a-zA-Z0-9\.\_]*)/stats/$", views.stats_view, name="stats_view"),
    re_path(r"^user/(?P<username>[a-zA-Z0-9\.\_]*)/challenges/$", views.challenges_view, name="challenges_view"),
    path("feed/", views.feed_view, name="feed_view"),
    path("feed/clap/", views.clap_view, name="clap_view"),
    path("challenge/<int:game_id>/", views.challenge_view, name="challenge_view"),
    path("challenge/<int:game_id>/shared/", views.challenge_shared_view, name="challenge_shared_view"),
    path("challenge/<int:game_id>/results/", views.challenge_board_view, name="challenge_board_view"),
    path("daily/archive/", views.daily_archive_view, name="daily_archive_view"),
    re_path(r"^daily/(?P<day>\d{4}-\d{2}-\d{2})/$", views.past_daily_view, name="past_daily_view"),
    path("account/edit/", views.edit_profile_view, name="edit_profile_view"),
    path("account/avatar/", views.avatar_view, name="avatar_view"),
    path("account/avatar/looks/", views.looks_view, name="looks_view"),
    path("account/avatar/preview/", views.avatar_preview_view, name="avatar_preview_view"),

    path("signup/", views.signup_view, name="signup_view"),
    path("signup/done/", views.signup_done_view, name="signup_done_view"),
    
    path("login/", views.login_view, name="login_view"),
    path("login/done/", views.login_done_view, name="login_done_view"),

    path("logout/", views.logout_view, name="logout_view"),

    # request a password change
    path('password_reset/', views.password_reset_view, name='password_reset_view'),
    # link from email (query parameters)
    path('password_reset/submit/', views.password_reset_submit_view, name='password_reset_submit_view'),
    path('password_reset/done/', views.password_reset_done_view, name='password_reset_done_view'),

    # --- App ---

    path("play/", views.play_view, name="play_view"),

    path("games/<slug:game_mode>/", views.game_view, name="game_view"),
    path("games/<slug:game_mode>/<int:game_id>/", views.game_by_id_view, name="game_by_id_view"),
    path("games/<slug:game_mode>/<int:game_id>/submit/", views.game_submit_view, name="game_submit_view"),
    path("games/<slug:game_mode>/<int:game_id>/forfeit/", views.game_forfeit_view, name="game_forfeit_view"),

    path("leaderboard/", views.leaderboard_view, name="leaderboard_view"),
]

