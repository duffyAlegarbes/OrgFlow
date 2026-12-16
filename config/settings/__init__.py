"""Settings are environment-driven; see base.py and .env.example.

DJANGO_SETTINGS_MODULE=config.settings      -> normal (dev/prod decided by env vars)
DJANGO_SETTINGS_MODULE=config.settings.test -> fast, isolated test settings
"""

from .base import *  # noqa: F401,F403
