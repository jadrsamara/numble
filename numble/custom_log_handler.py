import os
import re
import logging
import hashlib
import requests
import json
import gzip

from io import BytesIO

# Configuration for New Relic
NEW_RELIC_API_KEY = os.environ['NEW_RELIC_API_KEY']
NEW_RELIC_LOG_API_URL = os.environ['NEW_RELIC_LOG_API_URL']


# --- Redaction helpers: never ship secrets (passwords, tokens, cookies) to the log backend ---

REDACTED = '[REDACTED]'

SENSITIVE_FIELDS = {
    'password', 'password1', 'password2', 'old_password', 'new_password1', 'new_password2',
    'csrfmiddlewaretoken', 'token',
}

SENSITIVE_COOKIES = {'sessionid', 'csrftoken'}

SENSITIVE_HEADERS = {'HTTP_COOKIE', 'HTTP_AUTHORIZATION', 'HTTP_X_CSRFTOKEN', 'HTTP_X_API_KEY'}

_TOKEN_QUERY_RE = re.compile(r'([?&]token=)[^&#\s\'"]*', re.IGNORECASE)


def redact_url(url):
    """Mask the value of any `token` query parameter in a URL / path."""
    if not isinstance(url, str):
        return url
    return _TOKEN_QUERY_RE.sub(r'\1' + REDACTED, url)


def redact_fields(data):
    """Return a copy of a dict with sensitive form fields masked."""
    if not isinstance(data, dict):
        return data
    return {k: (REDACTED if k.lower() in SENSITIVE_FIELDS else v) for k, v in data.items()}


def redact_cookies(cookies):
    """Return a copy of a cookie dict with session / csrf cookie values masked."""
    if not isinstance(cookies, dict):
        return cookies
    return {k: (REDACTED if k.lower() in SENSITIVE_COOKIES else v) for k, v in cookies.items()}


def is_sensitive_header(meta_key):
    return meta_key.upper() in SENSITIVE_HEADERS


def hash_identifier(value):
    """Short, non-reversible fingerprint so log lines can still be correlated."""
    if not value or value == '-':
        return '-'
    return hashlib.sha256(value.encode('utf-8')).hexdigest()[:12]


class NewRelicLogHandler(logging.Handler):
    def __init__(self, api_key, log_api_url):
        super().__init__()
        self.api_key = api_key
        self.log_api_url = log_api_url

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
                "cookies": redact_cookies(request.COOKIES),
                "content_type": request.content_type,
                "user": str(request.user),
            }
            logger_request = f"'{request.method} {full_path}'"

        log_data = [{
            "application": os.environ["NEW_RELIC_APP_NAME"],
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
        }]

        log_data_json = json.dumps(log_data)

        buffer = BytesIO()
        with gzip.GzipFile(fileobj=buffer, mode='w') as f:
            f.write(log_data_json.encode('utf-8'))
        compressed_data = buffer.getvalue()

        headers = {
            'Content-Encoding': 'gzip',
            'Content-Type': 'application/json',
            'X-Insert-Key': self.api_key
        }

        try:
            response = requests.post(self.log_api_url, headers=headers, data=compressed_data)
            if response.status_code != 202:
                print(f'Failed to send logs: {response.status_code}')
                print(response.text)
        except requests.exceptions.ConnectionError as e:
            print(e)

