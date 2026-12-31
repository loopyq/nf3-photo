from django.conf import settings
from unittest.mock import MagicMock, patch

import pytest
from django.test import Client

from apps.uploads.providers import StorageAuthError, StorageError, StorageQuotaUnavailable

from .models import Event


@pytest.mark.django_db
def test_event_slug_generated_disk_path_blank_until_provider_resolves(organizer):
    # disk_folder_path больше не выводится из slug в save() — его строит provider
    # из title (см. STATUS.md 2026-09-04: организатор ожидает узнаваемое имя папки
    # на Диске, не случайный slug). save() только генерирует slug/public_url.
    event = Event.objects.create(organizer=organizer, title="Свадьба Ани и Пети")
    assert len(event.slug) > 10
    assert event.disk_folder_path == ""
    assert event.public_url == f"{settings.PUBLIC_ORIGIN}/e/{event.slug}"


@pytest.mark.django_db
def test_create_event_requires_auth(client):
    resp = client.post("/api/events/", {"title": "Без входа"})
    assert resp.status_code in (401, 403)


@pytest.mark.django_db
def test_create_event_calls_storage_provider(auth_client, organizer):
    mock_provider = MagicMock()
    mock_provider.create_event_container.return_value = "app:/Мероприятия/Корпоратив"
    with patch("apps.events.views.get_default_provider", return_value=mock_provider):
        resp = auth_client.post("/api/events/", {"title": "Корпоратив"})
    assert resp.status_code == 201
    assert resp.json()["title"] == "Корпоратив"
    mock_provider.create_event_container.assert_called_once_with(organizer, "Корпоратив")

    event = Event.objects.get(title="Корпоратив")
    assert event.disk_folder_path == "app:/Мероприятия/Корпоратив"


@pytest.mark.django_db
def test_public_event_endpoint_no_auth_needed(client, organizer):
    event = Event.objects.create(organizer=organizer, title="Открытое мероприятие")
    resp = client.get(f"/api/events/{event.slug}/public/")
    assert resp.status_code == 200
    data = resp.json()
    assert data == {"title": "Открытое мероприятие", "slug": event.slug, "is_active": True}
    assert "organizer" not in data and "disk_folder_path" not in data


@pytest.mark.django_db
def test_create_event_rejected_without_csrf_token(organizer):
    # См. apps/accounts/auth.py — наш кастомный DRF-authentication класс обязан
    # сам проверять CSRF (в отличие от штатного SessionAuthentication из DRF).
    strict_client = Client(enforce_csrf_checks=True)
    session = strict_client.session
    session["organizer_id"] = organizer.id
    session.save()

    resp = strict_client.post("/api/events/", {"title": "Без CSRF-токена"})
    assert resp.status_code == 403


@pytest.mark.django_db
def test_disk_quota_unavailable_returns_200_not_502(auth_client):
    # Регресс от 2026-09-04: под scope app_folder Яндекс отдаёт 403 на общую квоту —
    # раньше это превращалось в 502 от нас, а Next.js крашил всю страницу мероприятия
    # ("This page couldn't load"), потому что 502 не входит в список кодов, которые
    # serverFetchJson трактует как "просто нет данных" (только 401/403).
    mock_provider = MagicMock()
    mock_provider.get_quota.side_effect = StorageQuotaUnavailable("403 под app_folder")
    with patch("apps.events.views.get_default_provider", return_value=mock_provider):
        resp = auth_client.get("/api/events/disk-quota/")
    assert resp.status_code == 200
    assert resp.json() == {"available": False}


@pytest.mark.django_db
def test_disk_quota_degrades_gracefully_on_any_storage_error(auth_client):
    # Второй похожий регресс: раньше ловили только StorageQuotaUnavailable отдельной
    # веткой — любая ДРУГАЯ ошибка (например, StorageAuthError на просроченный токен,
    # 401 от Яндекса) всё ещё давала 502 и роняла страницу мероприятия. Квота —
    # второстепенный виджет, любая ошибка провайдера должна гаситься одинаково.
    mock_provider = MagicMock()
    mock_provider.get_quota.side_effect = StorageAuthError("токен истёк")
    with patch("apps.events.views.get_default_provider", return_value=mock_provider):
        resp = auth_client.get("/api/events/disk-quota/")
    assert resp.status_code == 200
    assert resp.json() == {"available": False}


@pytest.mark.django_db
def test_delete_event_removes_disk_folder_and_db_record(auth_client, organizer):
    from apps.uploads.models import MediaAsset

    event = Event.objects.create(
        organizer=organizer, title="Удаляемое", disk_folder_path="app:/Мероприятия/Удаляемое"
    )
    MediaAsset.objects.create(
        event=event, disk_path="app:/Мероприятия/Удаляемое/x.jpg", media_type=MediaAsset.MEDIA_PHOTO
    )

    mock_provider = MagicMock()
    with patch("apps.events.views.get_default_provider", return_value=mock_provider):
        resp = auth_client.delete(f"/api/events/{event.slug}/")

    assert resp.status_code == 204
    mock_provider.delete_container.assert_called_once_with(organizer, "app:/Мероприятия/Удаляемое")
    assert not Event.objects.filter(id=event.id).exists()
    assert not MediaAsset.objects.filter(event_id=event.id).exists()  # CASCADE


@pytest.mark.django_db
def test_delete_event_without_disk_folder_skips_provider_call(auth_client, organizer):
    # disk_folder_path пуст (папка не успела создаться — см. "warning" при
    # создании) — нечего удалять на Диске, но само мероприятие удалить можно.
    event = Event.objects.create(organizer=organizer, title="Без папки", disk_folder_path="")

    mock_provider = MagicMock()
    with patch("apps.events.views.get_default_provider", return_value=mock_provider):
        resp = auth_client.delete(f"/api/events/{event.slug}/")

    assert resp.status_code == 204
    mock_provider.delete_container.assert_not_called()
    assert not Event.objects.filter(id=event.id).exists()


@pytest.mark.django_db
def test_delete_event_keeps_db_record_if_disk_deletion_fails(auth_client, organizer):
    # Если Диск не поддался — НЕ удаляем запись в БД, иначе теряем disk_folder_path,
    # единственный указатель на осиротевшую папку (см. комментарий в views.py).
    event = Event.objects.create(
        organizer=organizer, title="Проблемное", disk_folder_path="app:/Мероприятия/Проблемное"
    )

    mock_provider = MagicMock()
    mock_provider.delete_container.side_effect = StorageError("Яндекс недоступен")
    with patch("apps.events.views.get_default_provider", return_value=mock_provider):
        resp = auth_client.delete(f"/api/events/{event.slug}/")

    assert resp.status_code == 502
    assert Event.objects.filter(id=event.id).exists()


@pytest.mark.django_db
def test_delete_event_requires_ownership(auth_client):
    from apps.accounts.models import Organizer

    other = Organizer.objects.create(yandex_id="other-owner")
    event = Event.objects.create(organizer=other, title="Чужое")

    resp = auth_client.delete(f"/api/events/{event.slug}/")
    assert resp.status_code == 404
    assert Event.objects.filter(id=event.id).exists()


@pytest.mark.django_db
def test_events_scoped_to_organizer(auth_client, organizer):
    from apps.accounts.models import Organizer

    other = Organizer.objects.create(yandex_id="other")
    Event.objects.create(organizer=other, title="Чужое мероприятие")
    Event.objects.create(organizer=organizer, title="Своё мероприятие")

    resp = auth_client.get("/api/events/")
    titles = [item["title"] for item in resp.json()]
    assert titles == ["Своё мероприятие"]
