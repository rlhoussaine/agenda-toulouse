"""Settings of the server.

Everything that depends on the host comes from environment variables, so that changing
host changes no code:

* ``SECRET_KEY``: signs the sessions. Required, except in development.
* ``DATABASE_URL``: ``postgresql://user:password@host/name``. Required, except in development.
* ``FIELD_KEY``: encrypts the secrets of the two-factor authentication in the database.
* ``HOSTS``: names of the website, separated by commas.
* ``GOOGLE_CLIENT_ID`` and ``GOOGLE_CLIENT_SECRET``: "Sign in with Google". Hidden without them.
* ``EMAIL_HOST``, ``EMAIL_HOST_USER``, ``EMAIL_HOST_PASSWORD``, ``EMAIL_FROM``: sends the
  sign-in codes. Required, except in development.
* ``REVIEWS_SHOWN_FROM``: number of opinions from which they are shown. 5 by default.
* ``CLIENT_IP_HEADER``: header where the host writes the address of the visitor.
* ``DEVELOPMENT=1``: local work only. Never on a server.
"""

import os
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

import certifi

BASE_DIR = Path(__file__).resolve().parent.parent
DEVELOPMENT = os.environ.get("DEVELOPMENT") == "1"


def _read(name: str, development: str) -> str:
    """Return a required variable. Only development has a default value."""
    return os.environ.get(name, development) if DEVELOPMENT else os.environ[name]


DEBUG = DEVELOPMENT
SECRET_KEY = _read("SECRET_KEY", "development-only")
FIELD_KEY = _read("FIELD_KEY", "development-only")
ALLOWED_HOSTS = _read("HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = [
    "accounts.apps.AccountsConfig",
    "favourites",
    "reviews",
    "audience",
    "accounts.apps.SecureAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "allauth.mfa",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.csp",
            ]
        },
    }
]

# ─── Database ────────────────────────────────────────────────────────────────
_url = urlsplit(_read("DATABASE_URL", "postgresql://postgres@localhost/agenda"))
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(_url.path.removeprefix("/")),
        "USER": unquote(_url.username or ""),
        "PASSWORD": unquote(_url.password or ""),
        "HOST": _url.hostname,
        "PORT": _url.port or 5432,
        # Encrypted, and the certificate is always checked: the addresses given by the hosts
        # only ask for "sslmode=require", which accepts any certificate.
        "OPTIONS": dict(parse_qsl(_url.query))
        | ({} if DEVELOPMENT else {"sslmode": "verify-full", "sslrootcert": certifi.where()}),
        # The pooler of the host shares its connections between requests.
        "DISABLE_SERVER_SIDE_CURSORS": True,
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
# The limits on the number of attempts are counted in the cache. It must be shared by all the
# copies of the server, hence the database rather than the memory.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "cache",
    }
}

# ─── Accounts ────────────────────────────────────────────────────────────────
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ["allauth.account.auth_backends.AuthenticationBackend"]
LOGIN_URL = "account_login"
LOGIN_REDIRECT_URL = "account"
LOGOUT_REDIRECT_URL = "/"

ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*"]  # no password: nothing to steal nor to forget
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_EMAIL_VERIFICATION_BY_CODE_ENABLED = True
ACCOUNT_LOGIN_BY_CODE_ENABLED = True
ACCOUNT_LOGIN_BY_CODE_TIMEOUT = 10 * 60
ACCOUNT_EMAIL_VERIFICATION_BY_CODE_TIMEOUT = 10 * 60
ACCOUNT_DEFAULT_HTTP_PROTOCOL = "https"
ACCOUNT_EMAIL_NOTIFICATIONS = True  # tells the owner that the account has changed
ACCOUNT_SESSION_REMEMBER = True
ACCOUNT_CHANGE_EMAIL = True  # one address per account: a new one replaces it

SOCIALACCOUNT_ADAPTER = "accounts.adapters.SocialAccountAdapter"
# Google has checked the address: it opens the account that already has it.
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "SCOPE": ["openid", "email"],  # neither the name nor the picture
        "OAUTH_PKCE_ENABLED": True,
        "APPS": [
            {"client_id": GOOGLE_CLIENT_ID, "secret": os.environ.get("GOOGLE_CLIENT_SECRET", "")}
        ]
        if GOOGLE_CLIENT_ID
        else [],
    }
}

MFA_ADAPTER = "accounts.adapters.MFAAdapter"
MFA_SUPPORTED_TYPES = ["totp", "webauthn", "recovery_codes"]
MFA_PASSKEY_LOGIN_ENABLED = True
MFA_TOTP_ISSUER = "Agenda Toulouse"
MFA_WEBAUTHN_ALLOW_INSECURE_ORIGIN = DEVELOPMENT

# Number of opinions on a show from which everyone sees them.
REVIEWS_SHOWN_FROM = int(os.environ.get("REVIEWS_SHOWN_FROM", "5"))

# ─── E-mails ─────────────────────────────────────────────────────────────────
# Never the console on a server: the codes would be readable in its logs.
MAILERS = {
    "default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}
    if DEVELOPMENT
    else {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": os.environ["EMAIL_HOST"],
            "port": 587,
            "username": os.environ["EMAIL_HOST_USER"],
            "password": os.environ["EMAIL_HOST_PASSWORD"],
            "use_tls": True,
            "timeout": 10,
        },
    }
}
DEFAULT_FROM_EMAIL = _read("EMAIL_FROM", "agenda@localhost")

# ─── Security ────────────────────────────────────────────────────────────────
SECURE_SSL_REDIRECT = not DEVELOPMENT
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 0 if DEVELOPMENT else 365 * 24 * 3600
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not DEVELOPMENT
SESSION_COOKIE_NAME = "sessionid" if DEVELOPMENT else "__Host-session"
CSRF_COOKIE_NAME = "csrftoken" if DEVELOPMENT else "__Host-csrf"
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 30 * 24 * 3600
X_FRAME_OPTIONS = "DENY"
SECURE_CSP = {
    "default-src": ["'none'"],
    "script-src": ["'self'"],
    "style-src": ["'self'"],
    "font-src": ["'self'"],
    "img-src": ["'self'", "data:"],
    "connect-src": ["'self'"],
    "form-action": ["'self'", "https://accounts.google.com"],
    "base-uri": ["'none'"],
    "frame-ancestors": ["'none'"],
}
# Written by the host itself: a visitor cannot choose it to escape the limits.
ALLAUTH_TRUSTED_CLIENT_IP_HEADER = os.environ.get("CLIENT_IP_HEADER")

# ─── Texts and files ─────────────────────────────────────────────────────────
LANGUAGE_CODE = "fr"
TIME_ZONE = "Europe/Paris"
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
