"""Einstellungen des FeWo-Baukastens.

Alles, was sich zwischen Entwicklung und Betrieb unterscheidet, kommt aus Umgebungsvariablen.
Eine Übersicht aller Variablen steht in .env.example.
"""

import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=""):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    wert = os.environ.get(name)
    if wert is None:
        return default
    return wert.strip().lower() in {"1", "true", "yes", "ja", "on"}


def env_liste(name, default=""):
    return [teil.strip().lower() for teil in env(name, default).split(",") if teil.strip()]


DEBUG = env_bool("DEBUG", False)
PRODUKTION = env_bool("PRODUKTION", False)

SECRET_KEY = env("SECRET_KEY")
if not SECRET_KEY:
    if PRODUKTION:
        raise ImproperlyConfigured("SECRET_KEY fehlt. Im Betrieb muss ein geheimer Schlüssel gesetzt sein.")
    SECRET_KEY = "nur-fuer-die-entwicklung-nicht-im-betrieb-nutzen"

# Plattform: Vermieterbereich, Anmeldung, Admin, Kalender-Links und Vorschau laufen unter diesen Hostnamen.
# Jeder andere Hostname wird als Domain eines Vermieters gesucht (siehe apps/mandanten/middleware.py).
PLATTFORM_HOSTS = env_liste("PLATTFORM_HOSTS", "localhost,127.0.0.1,testserver")
PLATTFORM_URL = env("PLATTFORM_URL", "http://localhost:8000").rstrip("/")
PLATTFORM_NAME = env("PLATTFORM_NAME", "FeWo-Baukasten")
WEBSITE_URL_MUSTER = env("WEBSITE_URL_MUSTER", "http://{host}:8000" if DEBUG else "https://{host}")
CRON_TOKEN = env("CRON_TOKEN")
DEMO_SLUG = env("DEMO_SLUG", "alpenblick")

# Unbekannte Hostnamen lehnt die Mandanten-Middleware ab, deshalb hier kein fester Filter.
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "allauth",
    "allauth.account",
    "allauth.mfa",
    "apps.mandanten",
    "apps.wohnungen",
    "apps.preise",
    "apps.buchungen",
    "apps.kalender",
    "apps.website",
    "apps.verwaltung",
    "apps.plattform",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "apps.mandanten.middleware.MandantMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]

ROOT_URLCONF = "config.urls_plattform"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.mandanten.context.plattform",
            ],
        },
    }
]

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}", conn_max_age=60, conn_health_checks=True
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

LANGUAGE_CODE = "de"
# Eigene Übersetzungen gehen vor: allauth spricht dort in der Sie-Form (siehe locale/de).
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Europe/Berlin"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "media")))
# Ohne Object Storage liefert Django die Bildvarianten selbst aus (Entwicklung, docker compose).
MEDIEN_AUSLIEFERN = env_bool("MEDIEN_AUSLIEFERN", False)

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        if env_bool("STATIC_MANIFEST")
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}

# Bilder im Scaleway Object Storage (S3-kompatibel), sobald ein Bucket gesetzt ist.
if env("S3_BUCKET"):
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": env("S3_BUCKET"),
            "endpoint_url": env("S3_ENDPOINT", "https://s3.fr-par.scw.cloud"),
            "region_name": env("S3_REGION", "fr-par"),
            "access_key": env("S3_ACCESS_KEY"),
            "secret_key": env("S3_SECRET_KEY"),
            "custom_domain": env("S3_CUSTOM_DOMAIN") or None,
            "querystring_auth": False,
            "file_overwrite": False,
            "default_acl": None,
            "object_parameters": {"CacheControl": "public, max-age=31536000, immutable"},
        },
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

if env("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = env("EMAIL_HOST")
    EMAIL_PORT = int(env("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = env("EMAIL_HOST_USER")
    EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD")
    EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", EMAIL_PORT == 587)
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", f"{PLATTFORM_NAME} <buchung@localhost>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# Sicherheit im Betrieb hinter dem Proxy von Scaleway
if PRODUKTION:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("SSL_REDIRECT", True)
    SECURE_REDIRECT_EXEMPT = [r"^plattform/"]
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(env("HSTS_SEKUNDEN", "31536000"))
    # Bewusst ohne includeSubDomains und preload: Unter den Domains der Vermieter kann es
    # Subdomains geben, die wir nicht betreiben (zum Beispiel für E-Mail).
    SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

# Anmeldung über django-allauth: E-Mail und Passwort, Zwei-Faktor und Passkeys
LOGIN_URL = "account_login"
LOGIN_REDIRECT_URL = "/verwaltung/"
ACCOUNT_LOGOUT_REDIRECT_URL = "/konto/login/"
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
ACCOUNT_EMAIL_VERIFICATION = "none"
ACCOUNT_SESSION_REMEMBER = True
ACCOUNT_LOGIN_ON_PASSWORD_RESET = True
ACCOUNT_ADAPTER = "apps.mandanten.adapter.KontoAdapter"
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes", "webauthn"]
# Vermieter kommen nur mit zweitem Faktor (App-Code oder Passkey) in die Verwaltung. In der Entwicklung aus.
ZWEI_FAKTOR_PFLICHT = env_bool("ZWEI_FAKTOR_PFLICHT", PRODUKTION)
MFA_PASSKEY_LOGIN_ENABLED = True
MFA_TOTP_ISSUER = PLATTFORM_NAME
MFA_WEBAUTHN_ALLOW_INSECURE_ORIGIN = DEBUG

# Wie weit im Voraus Gäste buchen können
BUCHUNGSHORIZONT_TAGE = int(env("BUCHUNGSHORIZONT_TAGE", "540"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"konsole": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["konsole"], "level": env("LOG_LEVEL", "INFO")},
}
