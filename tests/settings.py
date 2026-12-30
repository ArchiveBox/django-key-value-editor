from django.core.management.utils import get_random_secret_key

SECRET_KEY = get_random_secret_key()
DEBUG = True
INSTALLED_APPS = ["django.contrib.staticfiles", "django_key_value_editor"]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
STATIC_URL = "/static/"
ROOT_URLCONF = "test_widgets"
TEMPLATES = [{"APP_DIRS": True, "BACKEND": "django.template.backends.django.DjangoTemplates"}]
MIDDLEWARE = ["django.middleware.csrf.CsrfViewMiddleware"]
