"""Settings for the local test suite. See play/tests.py for how to run it."""
import os

for key, value in {
    "SECRET_KEY": "test-only",
    "DJANGO_ALLOWED_HOSTS": "testserver localhost",
    "DJANGO_CSRF_TRUSTED_ORIGINS": "http://localhost",
    "DATABASE_URL": "postgres://unused:unused@localhost/unused",
    "NEW_RELIC_API_KEY": "test",
    "NEW_RELIC_LOG_API_URL": "http://newrelic.invalid/log/v1",
    "NEW_RELIC_APP_NAME": "numble-test",
    "AnonUserPass": "anon-test-pass",
    "MJ_APIKEY_PUBLIC": "test",
    "MJ_APIKEY_PRIVATE": "test",
    "MJ_TEMPLATE_ID": "1",
    "DOMAIN": "numble.one",
}.items():
    os.environ.setdefault(key, value)

from .settings import *  # noqa: E402,F401,F403

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
LOGGING = {"version": 1, "disable_existing_loggers": False}
