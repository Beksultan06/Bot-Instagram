import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {'1', 'true', 'yes', 'on'}


def env_csv(name: str, default: str = '') -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(',') if item.strip()]


SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', 'change-me-in-production')
DEBUG = env_bool('DEBUG', True)
ALLOWED_HOSTS = env_csv('ALLOWED_HOSTS', '*')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'bot',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

REST_FRAMEWORK = {
    'UNAUTHENTICATED_USER': None,
}

INSTAGRAM_BOT = {
    'VERIFY_TOKEN': os.getenv('VERIFY_TOKEN', ''),
    'APP_SECRET': os.getenv('APP_SECRET', ''),
    'ACCESS_TOKEN': os.getenv('ACCESS_TOKEN', ''),
    'API_VERSION': os.getenv('API_VERSION', 'v22.0'),
    'GRAPH_BASE_URL': os.getenv('GRAPH_BASE_URL', 'https://graph.instagram.com').rstrip('/'),
    'MESSAGING_ENDPOINT_ID': os.getenv('MESSAGING_ENDPOINT_ID', ''),
    'TRIGGER_MODE': os.getenv('TRIGGER_MODE', 'any'),
    'TRIGGER_REGEX': os.getenv('TRIGGER_REGEX', ''),
    'IGNORE_SELF': env_bool('IGNORE_SELF', True),
    'PUBLIC_HEART_REPLY': env_bool('PUBLIC_HEART_REPLY', True),
    'HEART_REPLY_TEXT': os.getenv('HEART_REPLY_TEXT', '❤️'),
    'DM_TEXT': os.getenv('DM_TEXT', '').replace('\\n', '\n').strip(),
}
