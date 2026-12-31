import os
import re
import logging
import hashlib
import requests
import json
import gzip
import queue
import threading
import time

from urllib.parse import urlsplit

from django.urls import Resolver404, resolve

# Configuration for New Relic
NEW_RELIC_API_KEY = os.environ['NEW_RELIC_API_KEY']
NEW_RELIC_LOG_API_URL = os.environ['NEW_RELIC_LOG_API_URL']


# --- Redaction helpers: never ship secrets (passwords, tokens, cookies) to the log backend ---

REDACTED = '[REDACTED]'

# matched anywhere in the name, so a new field like "current_password" is covered without listing it
SENSITIVE_NAME_RE = re.compile(r'password|token|email|cookie|auth|signature|key|secret|bypass', re.IGNORECASE)

_TOKEN_QUERY_RE = re.compile(r'([?&]token=)[^&#\s\'"]*', re.IGNORECASE)


def redact_url(url):
    """Mask the value of any `token` query parameter in a URL / path."""
    if not isinstance(url, str):
        return url
    return _TOKEN_QUERY_RE.sub(r'\1' + REDACTED, url)


def redact_fields(data):
    """Return a copy of a dict with secrets and email addresses masked (you can log in with an email as the username)."""
    if not isinstance(data, dict):
        return data
    return {k: (REDACTED if SENSITIVE_NAME_RE.search(k) or '@' in str(v) else v) for k, v in data.items()}


def hash_identifier(value):
    """Short, non-reversible fingerprint so log lines can still be correlated."""
    if not value or value == '-':
        return '-'
    return hashlib.sha256(value.encode('utf-8')).hexdigest()[:12]


# --- Stats: who did what, as plain fields on every log line ---

# anything that isn't a browser, or says it's a bot ("Cubot" is a phone brand)
BOT_RE = re.compile(r'^(?!mozilla/)|(?<!cu)bot|crawl|spider|http|headless', re.IGNORECASE)


def is_bot(request):
    return bool(BOT_RE.search(request.META.get('HTTP_USER_AGENT', '')))


def page_name(match):
    return (match.url_name or '').removesuffix('_view')


def visit_info(request):
    """The visitor, and the page they are on."""
    meta, user, match = request.META, getattr(request, 'user', None), getattr(request, 'resolver_match', None)
    member = user is not None and user.is_authenticated
    return {
        # Cloudflare sits in front of Vercel, so Vercel's own headers describe Cloudflare's server; they only fit previews
        "client_ip": meta.get('HTTP_CF_CONNECTING_IP') or meta.get('HTTP_X_FORWARDED_FOR', meta.get('REMOTE_ADDR', '')).split(',')[0],
        "username": user.username if member else 'guest',
        "user_id": user.pk if member else None,  # stays the same when the username changes
        "visitor": getattr(request, 'visitor', None),  # same browser, logged in or not
        "new_visitor": getattr(request, 'new_visitor', None),
        "country": meta.get('HTTP_CF_IPCOUNTRY') or meta.get('HTTP_X_VERCEL_IP_COUNTRY'),
        "device": 'phone' if 'Mobile' in meta.get('HTTP_USER_AGENT', '') else 'computer',
        "bot": is_bot(request),
        "page": page_name(match) if match else None,
        "mode": match.kwargs.get('game_mode') if match else None,
    }


# not counted as pages opened: everyone lands on these
UNCOUNTED_PAGES = {'index', 'signup', 'signup_done', 'health'}


def page_opened(request, response):
    """The page_opened event for a page a person opened, and where they came from. Empty for anything else."""
    match = request.resolver_match
    if (request.method != 'GET' or response.status_code != 200 or 'HTTP_HX_REQUEST' in request.META
            or is_bot(request) or page_name(match) in UNCOUNTED_PAGES):
        return {}
    came_from = urlsplit(request.META.get('HTTP_REFERER', ''))
    from_page = None
    if came_from.netloc == request.get_host():
        try:
            from_page = page_name(resolve(came_from.path))
        except Resolver404:
            pass
    return {
        "event": "page_opened",
        "from_page": from_page,
        "from_site": came_from.netloc if came_from.netloc not in ('', request.get_host()) else None,
        "themes_off": bool(request.COOKIES.get('no_themes')),
    }


def log_event(request, message, event, **details):
    """Log something a visitor did. In New Relic: FROM Log SELECT count(*) WHERE event = '...' FACET any detail."""
    logging.getLogger("django").info(message, extra={"request": request, "logger_message": message, "stats": {"event": event, **details}})


class NewRelicLogHandler(logging.Handler):
    """Sends log lines to New Relic from a background thread, so no player waits for it.
    Lines that pile up while one send is on its way go out together, over a connection kept open."""

    def __init__(self, api_key, log_api_url, background=True):
        super().__init__()
        self.api_key = api_key
        self.log_api_url = log_api_url
        self.session = requests.Session()
        self.queue = queue.Queue() if background else None
        if background:
            threading.Thread(target=self.send_forever, daemon=True).start()

    def emit(self, record):

        parsed_request = getattr(record, 'parsed_request', {})
        request = getattr(record, 'request', {})
        logger_data = getattr(record, 'log_data', {})
        is_request_log = getattr(record, 'request_log', {})
        logger_message = getattr(record, 'logger_message', {})

        log_entry = redact_url(self.format(record))

        is_wsgi_request = False
        if str(type(request)).__contains__('wsgi'):
            is_wsgi_request = True

        logger_request = None

        if is_request_log != True and request != {} and is_wsgi_request:
            full_path = redact_url(request.get_full_path())
            parsed_request = {
                "method": request.method,
                "body": redact_fields(request.POST.dict()),
                "url": redact_url(request.build_absolute_uri()),
                "path": full_path,
                "request": f"'{request.method} {full_path}'",
                "content_type": request.content_type,
                "user": str(request.user),
            }
            logger_request = f"'{request.method} {full_path}'"

        line = {
            "application": os.environ["NEW_RELIC_APP_NAME"],
            "site": os.environ.get("VERCEL_ENV", "other"),  # the website is "production"; Vercel previews are "preview"
            "debug_mode": os.environ.get("DEBUG", "").strip().lower() in ("1", "true", "yes", "on"),
            "level": record.levelname.lower(),
            "timestamp": record.created,
            "asctime": record.asctime,
            "created": record.created,
            "filename": record.filename,
            "funcName": record.funcName,
            "levelname": record.levelname,
            "module": record.module,
            "msg": log_entry,
            "name": record.name,
            "stack_info": record.stack_info,
            "logger.request": logger_request,
            "logger.message": logger_message,
            "logger": json.dumps(logger_data),
            "request": parsed_request,
            **(visit_info(request) if is_wsgi_request else {}),
            **getattr(record, 'stats', {}),
        }
        if self.queue:
            self.queue.put(line)
        else:
            self.send([line])

    def send_forever(self):
        while True:
            lines = [self.queue.get()]
            while len(lines) < 100 and not self.queue.empty():
                lines.append(self.queue.get())
            try:
                self.send(lines)
            finally:  # even if sending fails, never leave a flush waiting
                for _ in lines:
                    self.queue.task_done()

    def flush(self, seconds=None):
        """Wait until every line so far has been sent, or at most `seconds`."""
        deadline = time.monotonic() + seconds if seconds else None
        while self.queue and self.queue.unfinished_tasks and (deadline is None or time.monotonic() < deadline):
            time.sleep(.005)

    def send(self, lines):
        headers = {'Content-Encoding': 'gzip', 'Content-Type': 'application/json', 'X-Insert-Key': self.api_key}
        try:
            response = self.session.post(self.log_api_url, headers=headers, data=gzip.compress(json.dumps(lines).encode()), timeout=5)
            if response.status_code != 202:
                print(f'Failed to send logs: {response.status_code}')
                print(response.text)
        except Exception as e:  # a log problem must never break the site or stop the sending thread
            print(e)


def wait_for_new_relic(seconds):
    """Give this request's log lines a moment to leave: Vercel may pause the server once the page is sent."""
    for handler in logging.getLogger("django").handlers:
        if isinstance(handler, NewRelicLogHandler):
            handler.flush(seconds)
