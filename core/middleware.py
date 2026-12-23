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
