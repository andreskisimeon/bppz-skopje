from django.contrib.sessions import middleware as sessions
from django.http import HttpResponseBadRequest

CSP = "; ".join(
    [
        "default-src 'self'",
        "img-src 'self' data: blob:",  # the map draws its pieces in the browser
        "style-src 'self' 'unsafe-inline'",  # Django admin uses style attributes
        "script-src 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
        "base-uri 'none'",
        "object-src 'none'",
    ]
)


class SecurityHeadersMiddleware:
    """Headers Django does not set itself: CSP, no indexing, no caching of private pages."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if "%00" in request.META.get("QUERY_STRING", ""):  # a NUL cannot be searched for: PostgreSQL refuses it
            response = HttpResponseBadRequest("Неправилна адреса.", content_type="text/plain; charset=utf-8")
        else:
            response = self.get_response(request)
        response.setdefault("Content-Security-Policy", CSP)
        response.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
        if not request.path.startswith("/static/"):
            response.setdefault("Cache-Control", "no-store")
        return response


class SessionMiddleware(sessions.SessionMiddleware):
    """Every request keeps the login from running out, except those a page makes on its own (`not_activity`):
    a home page left open must still log out after 30 minutes without use."""

    def process_response(self, request, response):
        if getattr(response, "not_activity", False) and not request.session.modified:
            return response
        return super().process_response(request, response)
