from django.db import models


class MediaAsset(models.Model):
    """Метаданные загрузки. Самого файла в БД нет — он ретранслирован в Диск
    организатора (см. providers.py) и на сервере не хранится (см. PLAN.md §2)."""

    STATUS_PENDING = "pending"
    STATUS_COMPLETED = "completed"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_PENDING, "В процессе"),
        (STATUS_COMPLETED, "Загружено"),
        (STATUS_FAILED, "Ошибка"),
    ]

    MEDIA_PHOTO = "photo"
    MEDIA_VIDEO = "video"
    MEDIA_TYPE_CHOICES = [(MEDIA_PHOTO, "Фото"), (MEDIA_VIDEO, "Видео")]

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="media_assets"
    )
    disk_path = models.CharField(max_length=768)
    original_filename = models.CharField(max_length=255, blank=True)
    media_type = models.CharField(max_length=10, choices=MEDIA_TYPE_CHOICES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_PENDING)
    uploader_nickname = models.CharField(max_length=80, blank=True)
    uploader_device_token = models.CharField(max_length=64, blank=True, db_index=True)
    size_bytes = models.PositiveBigIntegerField(default=0)
    error_detail = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "uploads"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.original_filename or self.disk_path} [{self.status}]"
