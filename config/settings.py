"""Django settings for the Uzbek semantic search project.

All deployment-specific values come from environment variables (see .env.example).
Defaults are production-safe; local development enables DEBUG explicitly.
"""

from __future__ import annotations

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env_str(name: str, default: str = "") -> str:
    """Value of an environment variable; unset or empty means ``default``."""
    return os.environ.get(name, "").strip() or default


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ImproperlyConfigured(f"{name} must be an integer, got {value!r}") from exc


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in env_str(name, default).split(",") if item.strip()]


# --- Core -------------------------------------------------------------------

DEBUG = env_bool("DJANGO_DEBUG", default=False)

SECRET_KEY = env_str("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is false.")
    SECRET_KEY = "insecure-development-only-key"

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
# The container health check calls http://127.0.0.1:8000/healthz/ from inside the container,
# so loopback names must stay allowed even when only the public domain is configured.
for _loopback in ("localhost", "127.0.0.1"):
    if "*" not in ALLOWED_HOSTS and _loopback not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_loopback)
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "apps.documents",
    "apps.search",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.messages.context_processors.messages",
                "apps.documents.context_processors.app_settings",
            ],
        },
    },
]

# --- Database ---------------------------------------------------------------

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env_str("POSTGRES_DB", "semantic_search"),
        "USER": env_str("POSTGRES_USER", "semantic_search"),
        "PASSWORD": env_str("POSTGRES_PASSWORD", "semantic_search"),
        "HOST": env_str("POSTGRES_HOST", "localhost"),
        "PORT": env_str("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": env_int("POSTGRES_CONN_MAX_AGE", 60),
        "CONN_HEALTH_CHECKS": True,
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# No authentication and no sessions: flash messages live in a signed cookie.
MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"

# --- Internationalisation ---------------------------------------------------

LANGUAGE_CODE = "uz"
TIME_ZONE = env_str("DJANGO_TIME_ZONE", "Asia/Tashkent")
USE_I18N = True
USE_TZ = True

# --- Static and media files -------------------------------------------------

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        ),
        # Static files are public: keep them world-readable even though uploads use 0o640.
        # collectstatic runs as root at build time and the app runs as an unprivileged user.
        "OPTIONS": {"file_permissions_mode": 0o644, "directory_permissions_mode": 0o755},
    },
}

# Uploaded PDFs are NOT exposed via MEDIA_URL; they are streamed by a view that
# looks documents up by primary key, so no arbitrary path can be requested.
MEDIA_ROOT = Path(env_str("MEDIA_ROOT", str(BASE_DIR / "media")))

# --- Upload limits ----------------------------------------------------------

MAX_UPLOAD_SIZE_MB = env_int("MAX_UPLOAD_SIZE_MB", 50)
MAX_UPLOAD_SIZE = MAX_UPLOAD_SIZE_MB * 1024 * 1024
MAX_PDF_PAGES = env_int("MAX_PDF_PAGES", 1000)
MAX_FILES_PER_UPLOAD = env_int("MAX_FILES_PER_UPLOAD", 10)
DATA_UPLOAD_MAX_NUMBER_FILES = MAX_FILES_PER_UPLOAD
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024  # larger files are spooled to disk
FILE_UPLOAD_PERMISSIONS = 0o640

# --- Embedding model and search ---------------------------------------------

EMBEDDING_MODEL = env_str("EMBEDDING_MODEL", "intfloat/multilingual-e5-small")
# Must match the vector column dimension in apps/documents/migrations.
EMBEDDING_DIMENSION = 384
# The ONNX export published in the model repository, run with ONNX Runtime (no PyTorch).
# Default: full precision, same vectors as the PyTorch model. The int8-quantised copy
# "onnx/model_qint8_avx512_vnni.onnx" needs ~330 MB less RAM and indexes ~1.5x faster,
# but ranked worse on our evaluation (docs/PERFORMANCE.md).
EMBEDDING_ONNX_FILE = env_str("EMBEDDING_ONNX_FILE", "onnx/model.onnx")
# SentencePiece file of the model (XLM-RoBERTa vocabulary).
EMBEDDING_TOKENIZER_FILE = env_str("EMBEDDING_TOKENIZER_FILE", "sentencepiece.bpe.model")
# Pinned commit of the model repository: the same files are downloaded on every server.
EMBEDDING_MODEL_REVISION = env_str(
    "EMBEDDING_MODEL_REVISION", "614241f622f53c4eeff9890bdc4f31cfecc418b3"
)
EMBEDDING_BATCH_SIZE = env_int("EMBEDDING_BATCH_SIZE", 16)
EMBEDDING_QUERY_PREFIX = "query: "
EMBEDDING_PASSAGE_PREFIX = "passage: "
EMBEDDING_THREADS = env_int("EMBEDDING_THREADS", 0)  # 0 = ONNX Runtime default (all cores)
HF_HOME = env_str("HF_HOME", str(Path.home() / ".cache" / "huggingface"))

CHUNK_MAX_TOKENS = env_int("CHUNK_MAX_TOKENS", 256)
CHUNK_OVERLAP_TOKENS = env_int("CHUNK_OVERLAP_TOKENS", 50)
CHUNK_MIN_TOKENS = env_int("CHUNK_MIN_TOKENS", 25)

SEARCH_RESULT_LIMIT = env_int("SEARCH_RESULT_LIMIT", 10)
SEARCH_CANDIDATE_LIMIT = env_int("SEARCH_CANDIDATE_LIMIT", 60)
SEARCH_MIN_QUERY_LENGTH = 2
SEARCH_MAX_QUERY_LENGTH = 500
SEARCH_HIGHLIGHT_SENTENCES = env_bool("SEARCH_HIGHLIGHT_SENTENCES", default=True)

# Uzbek Cyrillic text is transliterated to Latin before embedding (see docs).
TRANSLITERATE_CYRILLIC = env_bool("TRANSLITERATE_CYRILLIC", default=True)

# --- Background indexing (Celery + Redis) ----------------------------------
# Redis carries the "index document N" messages; the indexing state itself lives
# in the Document row, so no result backend is needed.

CELERY_BROKER_URL = env_str("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
# A message is acknowledged only after the task finished: if the worker dies in the
# middle of a document, Redis gives the message to the next worker.
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
# One document at a time per worker: indexing is CPU-bound and the model uses all cores.
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
# Unacknowledged messages return to the queue after this time. It must be longer than
# indexing the largest document takes (1000 pages: ~10 minutes on a laptop CPU).
CELERY_BROKER_TRANSPORT_OPTIONS = {
    "visibility_timeout": env_int("CELERY_VISIBILITY_TIMEOUT", 3 * 60 * 60)
}
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
# If Redis drops while a document is being indexed, finish it: the redelivered message
# is skipped because the document is no longer pending.
CELERY_WORKER_CANCEL_LONG_RUNNING_TASKS_ON_CONNECTION_LOSS = False
CELERY_WORKER_HIJACK_ROOT_LOGGER = False  # keep Django's LOGGING format
CELERY_WORKER_SEND_TASK_EVENTS = False

# --- Security ---------------------------------------------------------------

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
CSRF_COOKIE_HTTPONLY = False  # HTMX reads the token from the page, not the cookie

# Enable only when the app is served over HTTPS (e.g. behind a TLS proxy).
_HTTPS = env_bool("DJANGO_HTTPS", default=False)
CSRF_COOKIE_SECURE = _HTTPS
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", default=False)
SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]  # internal plain-HTTP health check
SESSION_COOKIE_SECURE = _HTTPS  # also used by the cookie-based messages storage
SECURE_HSTS_SECONDS = env_int("DJANGO_HSTS_SECONDS", 0)
if env_bool("DJANGO_BEHIND_PROXY", default=False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# --- Logging ----------------------------------------------------------------

LOG_LEVEL = env_str("LOG_LEVEL", "INFO").upper()
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "%(asctime)s %(levelname)s [%(name)s] %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "plain"},
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "httpx": {"level": "WARNING"},
    },
}
