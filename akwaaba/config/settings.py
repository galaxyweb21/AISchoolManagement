"""Akwaaba – AI Event & Hotel Management. Twelve-factor settings (env driven)."""
import os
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
if not DEBUG and SECRET_KEY.startswith("dev-"):
    raise ImproperlyConfigured("Set a strong SECRET_KEY when DEBUG is off.")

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
    "core", "accounts", "organization", "hotels", "hospitality", "event", "billing",
    "inventory", "housekeeping", "laundry", "restaurant", "reports", "audit", "ai_engine", "notifications",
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

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.environ.get("TIME_ZONE", "Africa/Accra")
USE_I18N = True
LANGUAGES = [("en", "English"), ("fr", "French"), ("ar", "Arabic")]   # Django-shipped catalogs; others are handled by core.i18n
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", BASE_DIR / "media"))
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---- Production hardening -------------------------------------------------
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", 31536000))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_CONTENT_TYPE_NOSNIFF = True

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
EMAIL_ASYNC = env_bool("EMAIL_ASYNC", not TESTING)
EMAIL_MAX_ATTEMPTS = 6
