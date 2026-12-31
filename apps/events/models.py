from django.conf import settings
import secrets

from django.db import models


def generate_slug() -> str:
    # Длинный случайный slug — короткий/предсказуемый позволяет перебирать чужие
    # мероприятия и заливать файлы в чужой личный Диск. См. docs/PLAN.md §5/§11.
    return secrets.token_urlsafe(16)


class Event(models.Model):
    organizer = models.ForeignKey(
        "accounts.Organizer", on_delete=models.CASCADE, related_name="events"
    )
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=32, unique=True, default=generate_slug, editable=False)
    # Заполняется представлением после реального создания папки на Диске (см.
    # apps.events.views.EventListCreateView) — имя папки строится из title, с
    # разрешением коллизий, это требует сетевого вызова к Яндексу, поэтому не
    # делается тут же, в save(). См. STATUS.md 2026-09-04: раньше папка называлась
    # как slug ("sample-event") — организатору на Диске это ничего не
    # говорило, теперь называется как само мероприятие.
    disk_folder_path = models.CharField(max_length=512, editable=False, blank=True, default="")
    is_active = models.BooleanField(default=True)  # выключает приём файлов, закрывает только организатор

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "events"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} ({self.slug})"

    @property
    def public_url(self) -> str:
        return f"{settings.PUBLIC_ORIGIN}/e/{self.slug}"
