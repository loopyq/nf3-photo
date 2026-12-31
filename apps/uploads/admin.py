from django.contrib import admin

from .models import MediaAsset


@admin.register(MediaAsset)
class MediaAssetAdmin(admin.ModelAdmin):
    list_display = ("id", "event", "media_type", "status", "uploader_nickname", "size_bytes", "created_at")
    list_filter = ("status", "media_type")
    search_fields = ("original_filename", "uploader_nickname", "event__title")
    readonly_fields = ("disk_path", "created_at", "updated_at")
