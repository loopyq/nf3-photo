from rest_framework import serializers

from .models import Event


class EventSerializer(serializers.ModelSerializer):
    public_url = serializers.ReadOnlyField()
    media_count = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = ["id", "title", "slug", "public_url", "is_active", "media_count", "created_at"]
        read_only_fields = ["id", "slug", "public_url", "media_count", "created_at"]

    def get_media_count(self, obj):
        return obj.media_assets.filter(status="completed").count()


class EventCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Event
        fields = ["title"]


class EventPublicSerializer(serializers.ModelSerializer):
    """Для страницы гостя — сознательно не включает organizer/disk_folder_path."""

    class Meta:
        model = Event
        fields = ["title", "slug", "is_active"]
