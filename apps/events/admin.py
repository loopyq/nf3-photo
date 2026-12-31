from django.contrib import admin

from .models import Event


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "slug", "organizer", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("title", "slug", "organizer__display_name")
    readonly_fields = ("slug", "disk_folder_path", "created_at", "updated_at")
