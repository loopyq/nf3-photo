import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("nf3photo")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "refresh-expiring-organizer-tokens": {
        "task": "apps.accounts.tasks.refresh_expiring_tokens",
        "schedule": crontab(minute="*/15"),
    },
    "sweep-stuck-uploads": {
        "task": "apps.uploads.tasks.sweep_stuck_uploads",
        "schedule": crontab(minute="*/10"),
    },
}
