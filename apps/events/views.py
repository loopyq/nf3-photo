import io

import qrcode
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework.permissions import AllowAny

from apps.uploads.providers import StorageError, get_default_provider

from .models import Event
from .serializers import EventCreateSerializer, EventPublicSerializer, EventSerializer


class EventListCreateView(APIView):
    def get(self, request):
        events = Event.objects.filter(organizer=request.user)
        return Response(EventSerializer(events, many=True).data)

    def post(self, request):
        serializer = EventCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = Event(organizer=request.user, **serializer.validated_data)
        event.save()  # slug генерируется автоматически; disk_folder_path — ниже

        provider = get_default_provider()
        try:
            # Имя папки — по названию мероприятия, не по slug (см. models.Event и
            # STATUS.md 2026-09-04); при коллизии имён provider сам подберёт
            # неконфликтующее имя и вернёт итоговый путь.
            event.disk_folder_path = provider.create_event_container(request.user, event.title)
            event.save(update_fields=["disk_folder_path"])
        except StorageError as exc:
            # Мероприятие уже создано в БД — папку можно досоздать позже,
            # не откатываем запись, но сообщаем организатору о проблеме.
            return Response(
                {**EventSerializer(event).data, "warning": f"Папка на Диске не создана: {exc}"},
                status=status.HTTP_201_CREATED,
            )
        return Response(EventSerializer(event).data, status=status.HTTP_201_CREATED)


class EventDetailView(APIView):
    def get(self, request, slug):
        event = get_object_or_404(Event, slug=slug, organizer=request.user)
        return Response(EventSerializer(event).data)

    def patch(self, request, slug):
        event = get_object_or_404(Event, slug=slug, organizer=request.user)
        if "is_active" in request.data:
            event.is_active = bool(request.data["is_active"])
        if "title" in request.data:
            event.title = request.data["title"]
        event.save(update_fields=["is_active", "title", "updated_at"])
        return Response(EventSerializer(event).data)

    def delete(self, request, slug):
        """DELETE /api/events/<slug>/ — безвозвратно удаляет мероприятие: и
        запись в БД, и папку со всеми файлами на Яндекс.Диске организатора.
        Подтверждение ("вы уверены?", предупреждение о непустой папке) — на
        фронте, до этого запроса; сюда долетает уже подтверждённое намерение.

        Порядок важен: сначала Диск, потом БД. Если удаление на Диске упадёт —
        НЕ удаляем запись из БД, иначе теряем единственный указатель на путь
        (disk_folder_path) и организатору придётся искать осиротевшую папку
        руками. Обратный порядок было бы проще откатить, но тогда при сбое
        между шагами папка осталась бы, а сайт думал бы, что мероприятия нет."""
        event = get_object_or_404(Event, slug=slug, organizer=request.user)
        provider = get_default_provider()
        if event.disk_folder_path:
            try:
                provider.delete_container(request.user, event.disk_folder_path)
            except StorageError as exc:
                return Response(
                    {"detail": f"Не удалось удалить папку на Яндекс.Диске: {exc}"},
                    status=status.HTTP_502_BAD_GATEWAY,
                )
        event.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class EventPublicView(APIView):
    """GET /api/events/<slug>/public/ — минимум данных для страницы гостя, без
    авторизации (title/slug/is_active). Отдельно от EventDetailView намеренно:
    та требует организатора-владельца и отдаёт больше, чем гостю нужно видеть.

    authentication_classes = [] — тот же принцип, что и в EventUploadView: этот
    эндпоинт не должен зависеть от того, залогинен ли браузер зрителя как
    организатор (см. STATUS.md 2026-09-04). Здесь GET, CSRF не грозит, но незачем
    вообще трогать чужую сессию на заведомо публичной странице."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, slug):
        event = get_object_or_404(Event, slug=slug)
        return Response(EventPublicSerializer(event).data)


class EventQRView(APIView):
    """GET /api/events/<slug>/qr/ — QR-код ссылки на мероприятие, генерируется на
    лету (не хранится). См. PLAN.md §5."""

    def get(self, request, slug):
        event = get_object_or_404(Event, slug=slug, organizer=request.user)
        img = qrcode.make(event.public_url)
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        return HttpResponse(buffer.getvalue(), content_type="image/png")


class EventPublishView(APIView):
    """POST /api/events/<slug>/publish/ — нативная ссылка «поделиться» от Яндекс.Диска
    на папку мероприятия (подтверждено, что работает под app_folder-токеном, см.
    PLAN.md §4a от 2026-09-04). Необязательный бонус поверх собственной галереи в ЛК."""

    def post(self, request, slug):
        event = get_object_or_404(Event, slug=slug, organizer=request.user)
        provider = get_default_provider()
        public_url = provider.publish_container(request.user, event.disk_folder_path)
        if not public_url:
            return Response({"detail": "Публикация недоступна для этой папки"}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({"yandex_public_url": public_url})


class DiskQuotaView(APIView):
    """GET /api/events/disk-quota/ — остаток места на Диске организатора, для
    предупреждения при создании мероприятия (обязателен платный Яндекс 360, см. PLAN.md §1).

    Обнаружено 2026-09-04 на проде: под scope cloud_api:disk.app_folder Яндекс
    отдаёт 403 на запрос общей квоты (see providers.StorageQuotaUnavailable) — это
    ограничение самого scope, не временная ошибка.

    Принципиально: квота — второстепенный виджет, не основная функция страницы
    мероприятия. Поэтому ЛЮБАЯ ошибка провайдера (истёкший токен, сеть, что угодно)
    гасится в available=false с 200, а не пробрасывается как 502 — иначе падает вся
    страница целиком (см. STATUS.md 2026-09-04, второй похожий баг найден тестом с
    заведомо невалидным токеном: 401 от Яндекса ловился отдельной веткой и тоже ронял
    страницу, хотя ловили только 403)."""

    def get(self, request):
        provider = get_default_provider()
        try:
            quota = provider.get_quota(request.user)
        except StorageError:
            return Response({"available": False})
        return Response(
            {
                "available": True,
                "used_bytes": quota.used_bytes,
                "total_bytes": quota.total_bytes,
                "available_bytes": quota.available_bytes,
            }
        )
