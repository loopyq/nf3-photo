from django.contrib import admin

from .models import Organizer


@admin.register(Organizer)
class OrganizerAdmin(admin.ModelAdmin):
    list_display = ("id", "display_name", "yandex_id", "token_revoked", "created_at")
    search_fields = ("display_name", "yandex_id", "email")
    readonly_fields = ("yandex_id", "created_at", "updated_at")
    # токены намеренно не в list_display/readonly полях как читаемый текст — модель
    # сама их шифрует, но лучше не давать админке лишний повод их отрендерить
    exclude = ("_access_token", "_refresh_token")
