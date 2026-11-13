from django.conf import settings


def client_ip(request):
    """Client IP, trusting X-Forwarded-For only for the configured number of proxies."""
    if request is None:
        return None
    count = getattr(settings, "AXES_IPWARE_PROXY_COUNT", 0)
    if count:
        forwarded = [p.strip() for p in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if p.strip()]
        if len(forwarded) >= count:
            return forwarded[-count]
    return request.META.get("REMOTE_ADDR")
