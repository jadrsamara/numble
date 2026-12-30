"""The site's addresses plus the owner's; only the owner's requests use these (see middleware/stats.py)."""
from django.urls import path

from numble.urls import urlpatterns as site
from . import owner_stats

urlpatterns = [
    path("stats/", owner_stats.stats_page, name="stats"),
    path("stats/map/", owner_stats.stats_map, name="stats_map"),
    *site,
]
