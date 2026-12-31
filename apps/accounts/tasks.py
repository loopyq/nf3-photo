import logging

from celery import shared_task
from django.utils import timezone

from . import yandex_oauth
from .models import Organizer

logger = logging.getLogger(__name__)


@shared_task
def refresh_expiring_tokens():
    """Периодическая задача (Celery beat, каждые 15 мин) — обновляет access_token
    организаторам, у которых он истекает в ближайший час. См. docs/PLAN.md §4.
    """
    soon = timezone.now() + timezone.timedelta(hours=1)
    qs = Organizer.objects.filter(token_revoked=False, token_expires_at__lte=soon)
    refreshed, revoked = 0, 0
    for organizer in qs:
        refresh_token = organizer.refresh_token
        if not refresh_token:
            continue
        try:
            token_data = yandex_oauth.refresh_access_token(refresh_token)
        except yandex_oauth.YandexOAuthError:
            logger.warning("Не удалось обновить токен organizer_id=%s — доступ отозван?", organizer.id)
            organizer.token_revoked = True
            organizer.save(update_fields=["token_revoked"])
            revoked += 1
            continue
        organizer.access_token = token_data["access_token"]
        if token_data.get("refresh_token"):
            organizer.refresh_token = token_data["refresh_token"]
        organizer.token_expires_at = yandex_oauth.token_expiry_from(token_data.get("expires_in", 0))
        organizer.save(update_fields=["_access_token", "_refresh_token", "token_expires_at"])
        refreshed += 1
    logger.info("refresh_expiring_tokens: обновлено=%s, отозвано=%s", refreshed, revoked)
    return {"refreshed": refreshed, "revoked": revoked}
