from functools import lru_cache

from django.conf import settings
from django.contrib.staticfiles import finders
from django.templatetags.static import static

LOGO = "img/logo.png"


@lru_cache(maxsize=1)
def logo_url():
    """URL of static/img/logo.png, or None while the file is not in the project."""
    return static(LOGO) if finders.find(LOGO) else None


def site(request):
    return {
        "ORG_NAME": settings.ORG_NAME,
        "ORG_FULL_NAME": settings.ORG_FULL_NAME,
        "DEMO_MODE": settings.DEMO_MODE,
        "TWO_STEP_REQUIRED": settings.TWO_STEP_REQUIRED,
        "LOGO_URL": logo_url(),
        "ASSISTANT": bool(settings.GROQ_API_KEY or settings.ANTHROPIC_API_KEY),
        "ACTIVE_FIRES": _active_fires(request),
    }


def _active_fires(request):
    """Number of fires not yet extinguished, for the menu; None for users who don't see the map."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not user.has_perm("aktivni.view_aktivenpozar"):
        return None
    from aktivni.models import AktivenPozar

    return AktivenPozar.active_count()
