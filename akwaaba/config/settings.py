"""Akwaaba – AI Event & Hotel Management. Twelve-factor settings (env driven)."""
import os
import sys
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent.parent
if load_dotenv:
    load_dotenv(BASE_DIR / ".env")


def env_bool(key, default=False):
    return os.environ.get(key, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(key, default=""):
    return [x.strip() for x in os.environ.get(key, default).split(",") if x.strip()]


DEBUG = env_bool("DEBUG", True)
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-insecure-change-me")
if not DEBUG and (SECRET_KEY.startswith("dev-") or len(SECRET_KEY) < 32):
    raise ImproperlyConfigured("Set a strong SECRET_KEY (32+ characters) when DEBUG is off.")

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")
RENDER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
if RENDER_HOST:
    ALLOWED_HOSTS.append(RENDER_HOST)
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_HOST}")

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles", "django.contrib.humanize",
    # Akwaaba apps
    "axes", "django_otp", "django_otp.plugins.otp_totp", "django_otp.plugins.otp_static", "core", "accounts", "organization", "hotels", "hospitality", "event", "billing",
    "inventory", "housekeeping", "laundry", "restaurant", "reports", "pricelists", "audit", "ai_engine", "notifications",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "organization.middleware.TenantMiddleware",
    "core.i18n.LanguageMiddleware",
    "audit.middleware.AuditContextMiddleware",
    "accounts.mfa.MFAMiddleware",
    "axes.middleware.AxesMiddleware",          # must be last
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:dashboard"
LOGOUT_REDIRECT_URL = "accounts:login"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "core.context.nav",
        "core.i18n.context",
    ]},
}]

def _database():
    """DATABASE_URL wins (Render, Docker, Heroku style). Otherwise DB_ENGINE=postgres|mysql|sqlite with DB_NAME / DB_USER /
    DB_PASSWORD / DB_HOST / DB_PORT. SQLite is the zero-setup default for quick local trials."""
    url = os.environ.get("DATABASE_URL")
    if url:
        cfg = dj_database_url.parse(url, conn_max_age=600, conn_health_checks=True)
    else:
        engine = os.environ.get("DB_ENGINE", "sqlite").strip().lower()
        common = {"NAME": os.environ.get("DB_NAME", "akwaaba"), "USER": os.environ.get("DB_USER", ""), "PASSWORD": os.environ.get("DB_PASSWORD", ""),
                  "HOST": os.environ.get("DB_HOST", "localhost"), "CONN_MAX_AGE": 600}
        if engine in ("postgres", "postgresql", "pgsql", "psql"):
            cfg = {"ENGINE": "django.db.backends.postgresql", "PORT": os.environ.get("DB_PORT", "5432"), "CONN_HEALTH_CHECKS": True, **common}
        elif engine in ("mysql", "mariadb"):
            cfg = {"ENGINE": "django.db.backends.mysql", "PORT": os.environ.get("DB_PORT", "3306"), **common}
        else:
            cfg = {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}
    if cfg["ENGINE"].endswith("mysql"):
        try:                                   # PyMySQL is pure Python (no compiler needed on Windows) and stands in for mysqlclient
            import pymysql
            pymysql.version_info = (2, 2, 1, "final", 0)
            pymysql.install_as_MySQLdb()
        except ImportError:
            pass
        opts = cfg.setdefault("OPTIONS", {})
        opts.setdefault("charset", "utf8mb4")
        opts.setdefault("init_command", "SET sql_mode='STRICT_TRANS_TABLES'")
    return cfg


DATABASES = {"default": _database()}

# ---- Two-step verification (TOTP) ------------------------------------------
# Enrolled users are always challenged. MFA_ENFORCE additionally forces the roles below to enrol (on by default in production).
MFA_ENABLED = env_bool("MFA_ENABLED", True)
MFA_ENFORCE = env_bool("MFA_ENFORCE", not DEBUG and "test" not in sys.argv)
MFA_REQUIRED_ROLES = env_list("MFA_REQUIRED_ROLES", "admin,manager,finance")
OTP_TOTP_ISSUER = os.environ.get("OTP_TOTP_ISSUER", "Akwaaba AI")

# ---- Login protection (django-axes) -----------------------------------------
# Lock a username + IP pair after repeated failures; unlocks after the cool-off. Disabled under `manage.py test`
# (tests log in without a request); the lockout itself is covered by core.tests_security.
import sys as _sys  # noqa: E402
from datetime import timedelta  # noqa: E402
AUTHENTICATION_BACKENDS = ["axes.backends.AxesStandaloneBackend", "django.contrib.auth.backends.ModelBackend"]
AXES_ENABLED = env_bool("AXES_ENABLED", "test" not in _sys.argv)
AXES_FAILURE_LIMIT = int(os.environ.get("AXES_FAILURE_LIMIT", 5))
AXES_COOLOFF_TIME = timedelta(minutes=int(os.environ.get("AXES_COOLOFF_MINUTES", 15)))
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
AXES_LOCKOUT_TEMPLATE = "registration/locked.html"
AXES_IPWARE_PROXY_COUNT = 1 if env_bool("TRUST_X_FORWARDED_FOR", False) else None
AXES_IPWARE_META_PRECEDENCE_ORDER = ("HTTP_X_FORWARDED_FOR", "REMOTE_ADDR") if env_bool("TRUST_X_FORWARDED_FOR", False) else ("REMOTE_ADDR",)

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": int(os.environ.get("PASSWORD_MIN_LENGTH", 12))}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.environ.get("TIME_ZONE", "Africa/Accra")
USE_I18N = True
LANGUAGES = [("en", "English"), ("fr", "French"), ("ar", "Arabic"), ("ha", "Hausa"), ("tw", "Twi"), ("ee", "Ewe"), ("gaa", "Ga")]
LOCALE_PATHS = [BASE_DIR / "locale"]          # gettext catalogs: locale/<lang>/LC_MESSAGES/django.po → .mo  (see README → Translations)
_EXTRA_LANG_INFO = {                           # languages Django doesn't know natively
    "ha": {"bidi": False, "code": "ha", "name": "Hausa", "name_local": "Hausa"},
    "tw": {"bidi": False, "code": "tw", "name": "Twi", "name_local": "Twi"},
    "ee": {"bidi": False, "code": "ee", "name": "Ewe", "name_local": "Eʋegbe"},
    "gaa": {"bidi": False, "code": "gaa", "name": "Ga", "name_local": "Gã"},
}
from django.conf import locale as _dj_locale  # noqa: E402
_dj_locale.LANG_INFO.update(_EXTRA_LANG_INFO)      # Django has no EXTRA_LANG_INFO setting; registering here lets get_language_info() know them
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", BASE_DIR / "media"))
USE_S3_MEDIA = bool(os.environ.get("AWS_STORAGE_BUCKET_NAME"))
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
if USE_S3_MEDIA:       # pip install -r requirements-s3.txt ; private bucket, files are served through expiring signed URLs
    STORAGES["default"] = {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": {
        "bucket_name": os.environ["AWS_STORAGE_BUCKET_NAME"], "region_name": os.environ.get("AWS_S3_REGION_NAME") or None,
        "endpoint_url": os.environ.get("AWS_S3_ENDPOINT_URL") or None, "default_acl": None, "querystring_auth": True,
        "querystring_expire": int(os.environ.get("AWS_QUERYSTRING_EXPIRE", 3600)), "file_overwrite": False}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---- Production hardening -------------------------------------------------
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", 31536000))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_HSTS_PRELOAD = env_bool("SECURE_HSTS_PRELOAD", False)
    SECURE_REFERRER_POLICY = "same-origin"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_AGE = int(os.environ.get("SESSION_COOKIE_AGE", 60 * 60 * 12))

# Set TRUST_X_FORWARDED_FOR=1 only when running behind a proxy that appends the client IP (Render, nginx, ALB).
TRUST_X_FORWARDED_FOR = env_bool("TRUST_X_FORWARDED_FOR", False)

LOGGING = {
    "version": 1, "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
}

# ---- Paystack -------------------------------------------------------------
# With no secret key configured the app runs a built-in *demo checkout* so the
# whole payment flow can be shown. Add real keys later to go live – no code change.
PAYSTACK_SECRET_KEY = os.environ.get("PAYSTACK_SECRET_KEY", "")
PAYSTACK_PUBLIC_KEY = os.environ.get("PAYSTACK_PUBLIC_KEY", "")
PAYSTACK_BASE_URL = "https://api.paystack.co"
PAYSTACK_DEMO_MODE = env_bool("PAYSTACK_DEMO_MODE", not PAYSTACK_SECRET_KEY)
if PAYSTACK_DEMO_MODE and not DEBUG and not os.environ.get("ALLOW_PAYSTACK_DEMO_IN_PRODUCTION"):
    # The demo checkout lets staff mark any payment "successful" without money moving – never allow it on a live site by accident.
    raise ImproperlyConfigured("PAYSTACK_DEMO_MODE is on with DEBUG off. Set PAYSTACK_SECRET_KEY (or ALLOW_PAYSTACK_DEMO_IN_PRODUCTION=1 for a staging demo).")
PAYSTACK_CURRENCY = os.environ.get("PAYSTACK_CURRENCY", "GHS")
SITE_URL = os.environ.get("SITE_URL", "http://localhost:8000")

# ---- AI -------------------------------------------------------------------
# Built-in models (forecasting, pricing, NLP, optimisation) need no keys.
# The concierge/briefing upgrades itself to a Groq-hosted LLM when a key is present.
GROQ_API_KEY = os.environ.get("GROQ_API_KEY") or os.environ.get("GROQ_API", "")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_BASE_URL = os.environ.get("GROQ_BASE_URL", "https://api.groq.com/openai/v1")

# ---- Pagination ------------------------------------------------------------
PAGE_SIZE = 20                      # default rows / cards per page; users can also pick 25
PAGE_SIZE_CHOICES = (20, 25)

# ---- Email (booking / check-in / check-out / invoices / alerts) --------------
# Emails are queued in an outbox and sent in the background. If there is no internet (or no SMTP server)
# the attempt fails *silently*, is logged, and is retried automatically later – the app never blocks or errors.
# ---- Email (booking / check-in / check-out / invoices / alerts) --------------
# Emails are queued in an outbox and sent in the background. If there is no internet (or no SMTP server)
# the attempt fails *silently*, is logged, and is retried automatically later – the app never blocks or errors.
import sys  # noqa: E402
TESTING = "test" in sys.argv

EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", 587))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")

# TLS vs SSL: never both. Gmail: 465 -> SSL, 587 -> TLS.
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", EMAIL_PORT == 465)
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", not EMAIL_USE_SSL)
if EMAIL_USE_SSL:
    EMAIL_USE_TLS = False           # Django forbids both; SSL wins.

EMAIL_TIMEOUT = int(os.environ.get("EMAIL_TIMEOUT", 10))
DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL",
    f"Akwaaba AI <{EMAIL_HOST_USER}>" if EMAIL_HOST_USER else "Akwaaba AI <no-reply@akwaaba.local>",
)

# SMTP backend whenever a host is configured; console backend otherwise (safe local dev).
EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND") or (
    "django.core.mail.backends.smtp.EmailBackend" if EMAIL_HOST
    else "django.core.mail.backends.console.EmailBackend"
)
# How queued emails leave the outbox:
#   inline – sent during the request (tests, local development)
#   worker – only stored; sent by `python manage.py process_outbox --loop` (or the scheduler cron) with retries + back-off
EMAIL_DELIVERY = os.environ.get("EMAIL_DELIVERY") or ("inline" if (TESTING or DEBUG) else "worker")
EMAIL_MAX_ATTEMPTS = 6
