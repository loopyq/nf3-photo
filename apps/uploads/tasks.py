import logging

from celery import shared_task
from django.utils import timezone

from .models import MediaAsset
from .providers import StorageError, get_default_provider

logger = logging.getLogger(__name__)

STUCK_AFTER_MINUTES = 30


@shared_task
def sweep_stuck_uploads():
    """Периодическая сверка (Celery beat, каждые 10 мин) — теперь, когда загрузка
    идёт синхронно в рамках одного запроса (см. PLAN.md §2/§4b, релей вместо href),
    'pending' надолго остаётся только если воркер упал посреди запроса (рестарт
    сервера и т.п.). Проверяем по факту, долетел ли файл на Диск, и закрываем статус."""
    threshold = timezone.now() - timezone.timedelta(minutes=STUCK_AFTER_MINUTES)
    stuck = MediaAsset.objects.filter(status=MediaAsset.STATUS_PENDING, created_at__lte=threshold)
    provider = get_default_provider()
    completed, failed = 0, 0
    for asset in stuck.select_related("event__organizer"):
        try:
            exists = provider.get_preview_url(asset.event.organizer, asset.disk_path) is not None
        except StorageError:
            exists = False
        if exists:
            asset.status = MediaAsset.STATUS_COMPLETED
            completed += 1
        else:
            asset.status = MediaAsset.STATUS_FAILED
            asset.error_detail = "Не подтверждено за 30 минут (сверка Celery)"
            failed += 1
        asset.save(update_fields=["status", "error_detail"])
    logger.info("sweep_stuck_uploads: завершено=%s, провалено=%s", completed, failed)
    return {"completed": completed, "failed": failed}
