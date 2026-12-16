import os
import secrets
import sys
from pathlib import Path

from config.database import postgres_settings
from config.envfile import read_env_file

BASE_DIR = Path(__file__).resolve().parent.parent
# Local secrets such as GEMINI_API_KEY and DATABASE_URL. Git ignores this file; see .env.example for the keys.
ENV_FILE = BASE_DIR.parent / ".env"
# Tests always run on a throwaway SQLite database, even when .env points the ERP at Supabase.
TESTING = sys.argv[1:2] == ["test"]
# DATABASE_URL in the environment wins over .env; set it to an empty value to force SQLite.
DATABASE_URL = "" if TESTING else os.environ.get("DATABASE_URL", read_env_file(ENV_FILE).get("DATABASE_URL", ""))
# Local state (session key, first admin, OJ reader tokens) belongs with the database it was made for.
STATE = Path(os.environ.get("GDG_ERP_STATE", BASE_DIR.parent / ".local" / ("erp-supabase" if DATABASE_URL else "erp")))
STATE.mkdir(parents=True, exist_ok=True)
secret_path = STATE / "session.key"
if not secret_path.exists():
    try:
        with secret_path.open("x", encoding="ascii") as secret_file:
            secret_file.write(secrets.token_hex(48))
    except FileExistsError:
        pass
SECRET_KEY = secret_path.read_text(encoding="ascii")
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "[::1]"]
# Extra public host names, e.g. ".trycloudflare.com" when the ERP is shared through a Cloudflare Tunnel.
# A leading dot also matches every subdomain. The tunnel serves HTTPS, so those origins are trusted for CSRF.
PUBLIC_HOSTS = os.environ.get("GDG_ERP_PUBLIC_HOSTS", read_env_file(ENV_FILE).get("GDG_ERP_PUBLIC_HOSTS", "")).split()
ALLOWED_HOSTS += PUBLIC_HOSTS
CSRF_TRUSTED_ORIGINS = ["https://" + ("*" + host if host.startswith(".") else host) for host in PUBLIC_HOSTS]
ROOT_URLCONF = "config.urls"
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "django.contrib.messages", "center",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware", "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True,
              "OPTIONS": {"context_processors": ["django.template.context_processors.request",
                    "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages",
                    "center.access.navigation"]}}]
DATABASES = {"default": postgres_settings(DATABASE_URL) if DATABASE_URL else
             {"ENGINE": "django.db.backends.sqlite3", "NAME": STATE / "erp.sqlite3",
              "OPTIONS": {"timeout": 12, "transaction_mode": "IMMEDIATE"}}}
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_TZ = True
LANGUAGE_CODE = "vi"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_NAME = "gdg_erp_session"
CSRF_COOKIE_NAME = "gdg_erp_csrf"
CSRF_FAILURE_VIEW = "center.views.csrf_failure"
SESSION_COOKIE_SAMESITE = "Strict"
CSRF_COOKIE_SAMESITE = "Strict"
LOGIN_URL = "/dang-nhap/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = LOGIN_URL
AUTH_PASSWORD_VALIDATORS = [{"NAME":"django.contrib.auth.password_validation.MinimumLengthValidator",
                             "OPTIONS":{"min_length":10}}]
