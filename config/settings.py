"""
Settings for the brigade operations system.

All deployment-specific values come from environment variables (see .env.example).
With DJANGO_DEBUG unset the settings are production-safe by default: HTTPS only,
secure cookies, HSTS. Development needs DJANGO_DEBUG=1 explicitly.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None, required=False):
    value = os.environ.get(name, default)
    if required and not value:
        raise ImproperlyConfigured(f"Environment variable {name} is required.")
    return value


def env_bool(name, default=False):
    return env(name, "1" if default else "0").strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


DEBUG = env_bool("DJANGO_DEBUG")

SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-insecure-key" if DEBUG else None, required=True)

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1" if DEBUG else "")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
# Hosting platforms that publish the public host name (Render).
if env("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(env("RENDER_EXTERNAL_HOSTNAME"))
    CSRF_TRUSTED_ORIGINS.append(f"https://{env('RENDER_EXTERNAL_HOSTNAME')}")
    # Free custom address of the demo (eu.org, DNS at Cloudflare). DEMO_DOMAIN="" turns it off.
    if env_bool("DEMO_MODE") and env("DEMO_DOMAIN", "bppz-skopje.eu.org"):
        ALLOWED_HOSTS.append(env("DEMO_DOMAIN", "bppz-skopje.eu.org"))
        CSRF_TRUSTED_ORIGINS.append(f"https://{env('DEMO_DOMAIN', 'bppz-skopje.eu.org')}")

# Behind a reverse proxy that passes the public host name in X-Forwarded-Host.
USE_X_FORWARDED_HOST = env_bool("DJANGO_USE_X_FORWARDED_HOST")

# Demo installation: banner on every page, demo accounts, no real data (see docs/DEMO.md).
DEMO_MODE = env_bool("DEMO_MODE")

# Second login step (authenticator app): on by default, off by default in demo mode. REQUIRE_TWO_STEP=0 / =1
# overrides it (brigade PC: switched off by the user on 2026-12-04, password only, local network).
TWO_STEP_REQUIRED = env_bool("REQUIRE_TWO_STEP", not DEMO_MODE)

# Name shown on screens. Still to be decided by the brigade (PLAN.md, decision 4).
ORG_NAME = env("ORG_NAME", "БППЗ Скопје")
ORG_FULL_NAME = env("ORG_FULL_NAME", "Бригада за противпожарна заштита на Град Скопје")

INSTALLED_APPS = [
    "core.admin_site.BrigadeAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "axes",
    "core",
    "accounts",
    "audit",
    "codebooks",
    "p1",
    "p2",
    "dokumenti",
    "statistika",
    "smeni",
    "aktivni",
    "vozila",
    "asistent",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "core.middleware.SecurityHeadersMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",  # before the login check, which leaves a message
    "accounts.middleware.RequireTwoStepMiddleware",
    "audit.middleware.AuditContextMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Must be last: turns lockouts raised by the auth backend into a response.
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.site",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

def _database():
    # EXTERNAL_DATABASE_URL (e.g. a free Neon database) wins over the hosting platform's DATABASE_URL,
    # so a demo can move off Render's expiring free database without touching render.yaml.
    url = env("EXTERNAL_DATABASE_URL") or env("DATABASE_URL")
    if url:  # postgres://user:password@host:port/name (hosting platforms)
        from urllib.parse import unquote, urlparse

        u = urlparse(url)
        return {
            "NAME": u.path.lstrip("/"), "USER": unquote(u.username or ""), "PASSWORD": unquote(u.password or ""),
            "HOST": u.hostname or "", "PORT": str(u.port or 5432),
        }
    return {
        "NAME": env("POSTGRES_DB", "bppz"),
        "USER": env("POSTGRES_USER", "bppz"),
        "PASSWORD": env("POSTGRES_PASSWORD", "bppz-dev" if DEBUG else None, required=True),
        "HOST": env("POSTGRES_HOST", "localhost"),
        "PORT": env("POSTGRES_PORT", "5432"),
    }


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        **_database(),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,  # a connection the database closed meanwhile (Neon pauses) is reopened
        # Server-side cursors cost extra round trips per list and do not work through connection poolers.
        "DISABLE_SERVER_SIDE_CURSORS": True,
        "OPTIONS": {"sslmode": env("POSTGRES_SSLMODE", "prefer")},
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Accounts and login -----------------------------------------------------

AUTH_USER_MODEL = "accounts.User"

AUTHENTICATION_BACKENDS = [
    # Axes first, so locked-out users are refused before the password is checked.
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 5}},  # user decision 2026-12-08 (was 12)
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:home"
LOGOUT_REDIRECT_URL = "accounts:login"

# Lock an account (username + IP) after 5 failed password attempts, for 30 minutes.
AXES_FAILURE_LIMIT = int(env("AXES_FAILURE_LIMIT", "5"))
AXES_COOLOFF_TIME = float(env("AXES_COOLOFF_HOURS", "0.5"))
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
AXES_LOCKOUT_TEMPLATE = "accounts/locked_out.html"
AXES_IPWARE_PROXY_COUNT = int(env("PROXY_COUNT", "0"))

# Authenticator app (TOTP) settings. django-otp also throttles wrong codes per device.
OTP_TOTP_ISSUER = ORG_NAME
OTP_TOTP_THROTTLE_FACTOR = 1

# Idle logout: the session expires 30 minutes after the last request, and on browser close.
SESSION_COOKIE_AGE = int(env("SESSION_IDLE_MINUTES", "30")) * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True

# --- HTTPS and security headers --------------------------------------------

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# Plain HTTP on the brigade's local network only (http://192.168.x.x), chosen 30.11.2026: everything above
# stays; only the HTTPS-only parts are off. Never with an address reachable from the internet.
PLAIN_HTTP_LAN = env_bool("DJANGO_PLAIN_HTTP_LAN")
# Address from the map pin through OpenStreetMap's Nominatim (internet). Off: everything stays on this server.
ADDRESS_LOOKUP = env_bool("MAP_ADDRESS_LOOKUP")
# Telegram bot (aktivni/telegram.py, docs/TELEGRAM.md): a new fire goes to its shift's group. No token: off.
TELEGRAM_BOT_TOKEN = env("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_API_BASE = env("TELEGRAM_API_BASE", "https://api.telegram.org")
TELEGRAM_BACKGROUND = True  # send in a thread after saving; tests send inline
# Assistant (asistent/, docs/ASISTENT.md): Groq's free plan, or Claude (paid). No key: off, nothing is sent.
GROQ_API_KEY = env("GROQ_API_KEY", "")
ANTHROPIC_API_KEY = env("ANTHROPIC_API_KEY", "")
ASISTENT_MESECNO_USD = float(env("ASISTENT_MESECNO_USD", "20") or 20)  # Claude only: no new questions above this, per month
ASISTENT_API_BASE = ""  # only for tests: a fake service
ASISTENT_BACKGROUND = True  # answer in a thread; tests answer inline
if PLAIN_HTTP_LAN and os.environ.get("RENDER_EXTERNAL_HOSTNAME"):
    raise ImproperlyConfigured("DJANGO_PLAIN_HTTP_LAN is for a local network only, not for a site on the internet.")

if not DEBUG and not PLAIN_HTTP_LAN:
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SSL_REDIRECT", True)
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(env("DJANGO_HSTS_SECONDS", str(60 * 60 * 24 * 365)))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False  # the city domain may host other sites
    SESSION_COOKIE_NAME = "__Host-sessionid"
    CSRF_COOKIE_NAME = "__Host-csrftoken"

# --- Language and time --------------------------------------------------------

LANGUAGE_CODE = "mk"
LANGUAGES = [("mk", "Македонски")]
TIME_ZONE = "Europe/Skopje"
USE_I18N = True
USE_TZ = True

# --- Static files -----------------------------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}

# --- Attached documents (scans) ------------------------------------------------

# Outside the web root; files are served only through a permission-checked view.
DOCUMENTS_ROOT = Path(env("DOCUMENTS_ROOT", str(BASE_DIR / "Dokumenti")))
DOCUMENT_MAX_BYTES = int(env("DOCUMENT_MAX_MB", "25")) * 1024 * 1024
DOCUMENT_MAX_FILES = 20
# Also keep each file's bytes in the database, for hosting that wipes its disk on restart (the free
# Render demo). On by default only in a demo installation.
DOCUMENTS_IN_DATABASE = env_bool("DOCUMENTS_IN_DATABASE", env_bool("DEMO_MODE"))
DATA_UPLOAD_MAX_NUMBER_FILES = DOCUMENT_MAX_FILES + 180  # over the limit above: a clear message, not a bare 400
FILE_UPLOAD_PERMISSIONS = 0o640
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o750

# --- Logging ------------------------------------------------------------------

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
    "loggers": {"axes": {"level": "WARNING"}},
}
