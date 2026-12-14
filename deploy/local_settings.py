from pathlib import Path

SECRET_KEY = Path('/etc/gdg-oj/site.key').read_text().strip()
DEBUG = False
ALLOWED_HOSTS = ['127.0.0.1', 'localhost']
SITE_NAME = 'GDGoc OJ'
SITE_LONG_NAME = 'GDGoc OJ'
TIME_ZONE = DEFAULT_USER_TIME_ZONE = 'Asia/Ho_Chi_Minh'
LANGUAGE_CODE = 'vi'
DEFAULT_USER_LANGUAGE = 'PY3'
REGISTRATION_OPEN = True
# Public host names (one per line or space separated, e.g. ".trycloudflare.com" for a Cloudflare Tunnel).
# When this file exists the OJ is reachable from the Internet, so self-registration is closed.
public_hosts = Path('/etc/gdg-oj/public-hosts')
if public_hosts.is_file():
    PUBLIC_HOSTS = public_hosts.read_text().split()
    ALLOWED_HOSTS += PUBLIC_HOSTS
    CSRF_TRUSTED_ORIGINS = ['https://' + ('*' + h if h.startswith('.') else h) for h in PUBLIC_HOSTS]
    REGISTRATION_OPEN = False
ROOT_URLCONF = 'gdg_urls'
INSTALLED_APPS += ('gdg_catalog',)
DATABASES = {'default': {
    'ENGINE': 'django.db.backends.mysql', 'NAME': 'gdgoj',
    'USER': 'gdgsite', 'HOST': 'localhost', 'OPTIONS': {'charset': 'utf8mb4'},
}}
CACHES = {'default': {
    'BACKEND': 'django.core.cache.backends.memcached.PyMemcacheCache',
    'LOCATION': '127.0.0.1:11211',
}}
STATIC_ROOT = '/var/lib/gdg-oj/static'
DMOJ_PROBLEM_DATA_ROOT = '/var/lib/gdg-oj/problems'
COMPRESS_ENABLED = False
CELERY_TASK_ALWAYS_EAGER = True
BRIDGED_JUDGE_ADDRESS = [('127.0.0.1', 9999)]
BRIDGED_DJANGO_ADDRESS = [('127.0.0.1', 9998)]
BRIDGED_DJANGO_CONNECT = ('127.0.0.1', 9998)

DMOJ_THEME_CSS = {'light': 'dark/style.css', 'dark': 'dark/style.css'}
