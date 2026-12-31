"""
Настройки nf3photo. Все секреты и окружение — через .env (см. .env.example).
Решения, зафиксированные в docs/PLAN.md, не менять здесь без сверки с планом.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env(key, default=None, required=False):
    value = os.environ.get(key, default)
    if required and not value:
        raise RuntimeError(f"Не задана обязательная переменная окружения: {key}")
    return value


def env_bool(key, default=False):
    return str(env(key, str(default))).strip().lower() in ("1", "true", "yes", "on")


def env_list(key, default=""):
    return [item.strip() for item in env(key, default).split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", required=True)
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")

# Ключ шифрования OAuth-токенов организаторов (Fernet). Хранить ОТДЕЛЬНО от
# бэкапов БД — см. docs/PLAN.md §9 (Фаза 3). Утечёт вместе с дампом — шифрование бессмысленно.
TOKEN_ENCRYPTION_KEY = env("TOKEN_ENCRYPTION_KEY", required=True)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "corsheaders",
    "apps.accounts",
    "apps.events",
    "apps.uploads",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME", required=True),
        "USER": env("DB_USER", required=True),
        "PASSWORD": env("DB_PASSWORD", required=True),
        "HOST": env("DB_HOST", "127.0.0.1"),
        "PORT": env("DB_PORT", "5432"),
    }
}

AUTH_PASSWORD_VALIDATORS = []  # у нас нет паролей — вход только через Яндекс OAuth

LANGUAGE_CODE = "ru-ru"
TIME_ZONE = "Europe/Moscow"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- DRF ---
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.auth.OrganizerSessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

SPECTACULAR_SETTINGS = {
    "TITLE": "nf3photo API",
    "DESCRIPTION": "Фото/видео с мероприятий — API для веб-фронтенда и будущего мобильного приложения",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# --- CORS: только наш собственный фронтенд, НЕ имеет отношения к CORS Яндекса (см. PLAN.md §4a) ---
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:3010"
)
CORS_ALLOW_CREDENTIALS = True

# Django 4+ требует явного списка origin'ов со схемой для небезопасных запросов (CSRF)
CSRF_TRUSTED_ORIGINS = env_list(
    "CSRF_TRUSTED_ORIGINS", "http://localhost:3000,http://localhost:3010,http://127.0.0.1:8010"
)

# Прод-хардненинг (Фаза 3) — по отдельному флагу, НЕ по DEBUG: Django-тестраннер сам
# всегда выставляет DEBUG=False во время тестов (стандартное поведение Django), так что
# завязка на DEBUG здесь сломала бы pytest. PRODUCTION_SECURITY выставляется только в
# systemd-юните (Environment=), не в .env — иначе его подхватят и локальная разработка, и тесты.
if env_bool("PRODUCTION_SECURITY", False):
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = True
    # nginx уже терминирует TLS и шлёт X-Forwarded-Proto (см. docs/deploy/nginx-nf3photo.conf) —
    # без этого Django видит только внутренний http:// между nginx и gunicorn и уйдёт в редирект-луп.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# --- Redis: кэш/rate-limit (db1) и Celery (db2). Redis установлен и изолирован
# индексами БД 2026-09-04, см. docs/STATUS.md ---
REDIS_URL = env("REDIS_URL", "redis://127.0.0.1:6379")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": f"{REDIS_URL}/1",
    }
}

CELERY_BROKER_URL = f"{REDIS_URL}/2"
CELERY_RESULT_BACKEND = f"{REDIS_URL}/2"
CELERY_TASK_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE

# --- Яндекс OAuth ---
YANDEX_OAUTH_CLIENT_ID = env("YANDEX_OAUTH_CLIENT_ID", "")
YANDEX_OAUTH_CLIENT_SECRET = env("YANDEX_OAUTH_CLIENT_SECRET", "")
YANDEX_OAUTH_REDIRECT_URI = env(
    "YANDEX_OAUTH_REDIRECT_URI", "http://localhost:3000/api/auth/yandex/callback/"
)

# --- Yandex SmartCaptcha: ключей ещё нет (пользователь получает отдельно, см.
# docs/PLAN.md §8/§12). Пока не заданы — проверка пропускается с предупреждением
# в логах, чтобы не блокировать разработку. НЕ забыть включить перед реальной эксплуатацией. ---
SMARTCAPTCHA_SERVER_KEY = env("SMARTCAPTCHA_SERVER_KEY", "")
SMARTCAPTCHA_ENABLED = bool(SMARTCAPTCHA_SERVER_KEY)

# --- Загрузка файлов (см. PLAN.md §1/§8/§11: 500 МБ, без докачки) ---
MAX_UPLOAD_SIZE_BYTES = int(env("MAX_UPLOAD_SIZE_MB", "500")) * 1024 * 1024
ALLOWED_UPLOAD_CONTENT_TYPES = env_list(
    "ALLOWED_UPLOAD_CONTENT_TYPES",
    "image/jpeg,image/png,image/heic,image/webp,video/mp4,video/quicktime,video/webm",
)
# Временные файлы загрузки (транзит, не постоянное хранение) — см. PLAN.md §2.
# Django сам удаляет их по завершении запроса.
FILE_UPLOAD_TEMP_DIR = str(BASE_DIR / "tmp_uploads")
os.makedirs(FILE_UPLOAD_TEMP_DIR, exist_ok=True)
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024  # выше — сразу во временный файл, не в память
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_SIZE_BYTES + 1024 * 1024

# --- Rate-limit: device+event, IP — только как щедрый предохранитель (PLAN.md §8) ---
RATELIMIT_DEVICE_PER_EVENT = (int(env("RATELIMIT_DEVICE_COUNT", "30")), int(env("RATELIMIT_DEVICE_WINDOW_S", "3600")))
RATELIMIT_IP_GLOBAL = (int(env("RATELIMIT_IP_COUNT", "300")), int(env("RATELIMIT_IP_WINDOW_S", "3600")))

# --- Sentry: DSN ещё не получен пользователем — инициализация no-op, пока не задан ---
SENTRY_DSN = env("SENTRY_DSN", "")
if SENTRY_DSN:
    import sentry_sdk

    sentry_sdk.init(dsn=SENTRY_DSN, traces_sample_rate=0.1, send_default_pii=False)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}

PUBLIC_ORIGIN = env("PUBLIC_ORIGIN", "http://localhost:3000").rstrip("/")
