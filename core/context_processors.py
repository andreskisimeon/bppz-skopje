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
    }
