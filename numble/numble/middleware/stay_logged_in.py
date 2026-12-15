from datetime import date


class StayLoggedInMiddleware:
    """Renew a logged-in player's session once a month, so anyone who visits within SESSION_COOKIE_AGE stays logged in."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        month = date.today().strftime("%Y-%m")
        if request.user.is_authenticated and request.session.get("renewed") != month:
            request.session["renewed"] = month  # a changed session is saved with a fresh expiry date
        return self.get_response(request)
