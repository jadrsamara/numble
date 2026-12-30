
"""
Middleware to log `*/api/*` requests and responses.
"""
import socket
import time
import json
import logging
import re
import uuid

from django.conf import settings

from custom_log_handler import wait_for_new_relic, REDACTED, SENSITIVE_NAME_RE, redact_url, redact_fields, hash_identifier, is_bot, page_opened

request_logger = logging.getLogger("django")

class RequestLogMiddleware:
    """Request Logging Middleware."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start_time = time.monotonic()

        # a random id per browser, so guests can be counted and told apart
        visitor = request.COOKIES.get("visitor", "")
        request.new_visitor = not re.fullmatch(r"[0-9a-f]{32}", visitor)
        request.visitor = uuid.uuid4().hex if request.new_visitor else visitor

        # request passes on to controller
        response = self.get_response(request)

        try:
            response.status_code
        except AttributeError:
            response.status_code = 500
            response.reason_phrase = 'Internal Server Error'

        if request.new_visitor and not is_bot(request):
            response.set_cookie("visitor", request.visitor, max_age=settings.SESSION_COOKIE_AGE, httponly=True,
                                samesite="Lax", secure=settings.SESSION_COOKIE_SECURE)

        if request.resolver_match and request.resolver_match.url_name in ("seen_view", "stats", "stats_map"):
            return response  # these repeat every few seconds or minutes, and are not worth a log line

        full_path = redact_url(request.get_full_path())

        parsed_request = {
            "method": request.method,
            "body": redact_fields(request.POST.dict()),
            "url": redact_url(request.build_absolute_uri()),
            "path": full_path,
            "content_type": request.content_type,
            "user": str(request.user),
        }

        log_data = {
            "remote_address": request.META.get("REMOTE_ADDR", ''),
            "server_hostname": socket.gethostname(),
            "response.status_code": response.status_code,
            "response.reason_phrase": response.reason_phrase,
            # hashed: still lets you group a visitor's requests without leaking the session cookie
            "session.id": hash_identifier(request.COOKIES.get("sessionid", '-')),
            "url_scheme": request.META.get("wsgi.url_scheme", ''),
            "request": f"'{request.method} {full_path}' {response.status_code} {response.reason_phrase}",
        }

        for http_header in request.META.keys():
            if http_header.lower().startswith('http'):
                if SENSITIVE_NAME_RE.search(http_header):
                    parsed_request[http_header] = REDACTED
                else:
                    parsed_request[http_header] = redact_url(request.META.get(http_header))

        parsed_request['client.ip'] = request.META.get('HTTP_X_FORWARDED_FOR', '-, -').split(', ')[0]
        log_data['logger.client.ip'] = request.META.get('HTTP_X_FORWARDED_FOR', '-, -').split(', ')[0]

        # Only logging "*/api/*" patterns
        if "/api/" in str(request.get_full_path()):
            req_body = json.loads(request.body.decode("utf-8")) if request.body else {}
            parsed_request["request_body"] = redact_fields(req_body)

        # add runtime to our log_data
        try:
            if response and response["content-type"] == "application/json":
                response_body = json.loads(response.content.decode("utf-8"))
                log_data["response_body"] = response_body
            log_data["run_time"] = f'{time.monotonic() - start_time:.2f}s'
        except TypeError:
            log_data["run_time"] = 'no response'

        # request_logger.info(msg=log_data["request"]+'&'+json.dumps(log_data))
        request_logger.info(msg=log_data["request"], extra={
            'request': request, 'parsed_request': parsed_request, 'log_data': log_data, 'request_log': True, 'stats': page_opened(request, response)})
        wait_for_new_relic(.3)

        return response

    # # Log unhandled exceptions as well
    # def process_exception(self, request, exception):
    #     try:
    #         raise exception
    #     except Exception as e:
    #         request_logger.exception("Unhandled Exception: " + str(e))
    #     return exception
