from unittest.mock import MagicMock, patch

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from apps.events.models import Event

from .models import MediaAsset
from .providers import StorageError, UploadResult, YandexDiskProvider, sanitize_folder_name


@pytest.fixture
def event(organizer):
    # disk_folder_path — как реально отдаёт create_event_container: БЕЗ конечного
    # "/" (см. регресс 2026-09-04 — старый пустой disk_folder_path в фикстуре не
    # ловил баг со слипанием имени файла с именем папки, т.к. "".startswith("") и
    # f"{''}{x}" не показывали разницы; теперь фикстура — как в проде).
    ev = Event.objects.create(organizer=organizer, title="Тестовое мероприятие")
    ev.disk_folder_path = "app:/Мероприятия/Тестовое мероприятие"
    ev.save(update_fields=["disk_folder_path"])
    return ev


def _fake_httpx_request(responses_by_path):
    """responses_by_path: path -> статус-код (int) или список статусов, отдаваемых
    по очереди при повторных PUT на этот же path."""
    calls = []

    def fake_request(method, url, headers=None, params=None, **kwargs):
        path = params["path"]
        calls.append(path)
        codes = responses_by_path.get(path, 201)
        if isinstance(codes, list):
            code = codes.pop(0) if codes else codes[-1]
        else:
            code = codes
        resp = MagicMock()
        resp.status_code = code
        resp.text = f"stub {code}"
        return resp

    return fake_request, calls


def test_sanitize_folder_name_strips_forbidden_chars_and_trims():
    assert sanitize_folder_name('Свадьба: "Аня/Петя" <2026>') == "Свадьба АняПетя 2026"
    assert sanitize_folder_name("   ") == "Мероприятие"
    assert sanitize_folder_name("A" * 300) == "A" * 120


@pytest.mark.django_db
def test_create_event_container_uses_title_not_slug(organizer):
    # Регресс от 2026-09-04: раньше папка называлась случайным slug'ом
    # ("sample-event") — организатор на Диске не понимал, что это.
    # Заодно регресс с двойным двоеточием ("app::/...", "app:".split("/") не режет
    # двоеточие) — путь родителя должен быть ровно "app:/Мероприятия".
    fake_request, calls = _fake_httpx_request({})
    with patch("httpx.request", side_effect=fake_request):
        path = YandexDiskProvider().create_event_container(organizer, "Свадьба Ани и Пети")

    assert path == "app:/Мероприятия/Свадьба Ани и Пети"
    assert calls == ["app:/Мероприятия", "app:/Мероприятия/Свадьба Ани и Пети"]
    assert not any("::" in p for p in calls)


@pytest.mark.django_db
def test_create_event_container_resolves_name_collision(organizer):
    # Два мероприятия с одинаковым названием не должны схлопнуться в одну папку.
    fake_request, calls = _fake_httpx_request(
        {
            "app:/Мероприятия": 409,  # уже существует с прошлого раза
            "app:/Мероприятия/Тест": 409,  # занято другим мероприятием
            "app:/Мероприятия/Тест (2)": 201,
        }
    )
    with patch("httpx.request", side_effect=fake_request):
        path = YandexDiskProvider().create_event_container(organizer, "Тест")

    assert path == "app:/Мероприятия/Тест (2)"


@pytest.mark.django_db
def test_create_event_container_raises_on_unexpected_status(organizer):
    fake_request, _ = _fake_httpx_request({"app:/Мероприятия/Тест": 500})
    with patch("httpx.request", side_effect=fake_request), pytest.raises(StorageError):
        YandexDiskProvider().create_event_container(organizer, "Тест")


@pytest.mark.django_db
@pytest.mark.parametrize("status_code", [204, 202, 404])
def test_delete_container_treats_success_codes_as_success(organizer, status_code):
    # 204 — удалено сразу; 202 — Яндекс удаляет асинхронно (не ждём, см. providers.py);
    # 404 — папки и так уже нет, идемпотентно, тоже не ошибка.
    fake_request, calls = _fake_httpx_request({"app:/Мероприятия/Тест": status_code})
    with patch("httpx.request", side_effect=fake_request):
        YandexDiskProvider().delete_container(organizer, "app:/Мероприятия/Тест")  # не должно бросить
    assert calls == ["app:/Мероприятия/Тест"]


@pytest.mark.django_db
def test_delete_container_raises_on_unexpected_status(organizer):
    fake_request, _ = _fake_httpx_request({"app:/Мероприятия/Тест": 500})
    with patch("httpx.request", side_effect=fake_request), pytest.raises(StorageError):
        YandexDiskProvider().delete_container(organizer, "app:/Мероприятия/Тест")


@pytest.mark.django_db
def test_upload_without_device_token_rejected(client, event):
    file = SimpleUploadedFile("photo.jpg", b"fake-bytes", content_type="image/jpeg")
    resp = client.post(f"/api/events/{event.slug}/uploads/", {"file": file})
    assert resp.status_code == 400
    assert "X-Device-Token" in resp.json()["detail"]


@pytest.mark.django_db
def test_upload_rejects_bad_content_type(client, event):
    file = SimpleUploadedFile("virus.exe", b"fake-bytes", content_type="application/x-msdownload")
    resp = client.post(
        f"/api/events/{event.slug}/uploads/", {"file": file}, HTTP_X_DEVICE_TOKEN="device-1"
    )
    assert resp.status_code == 415


@pytest.mark.django_db
def test_upload_success_creates_completed_media_asset(client, event):
    mock_provider = MagicMock()
    mock_provider.relay_upload.return_value = UploadResult(success=True, status_code=201)
    file = SimpleUploadedFile("photo.jpg", b"fake-bytes", content_type="image/jpeg")

    with patch("apps.uploads.views.get_default_provider", return_value=mock_provider):
        resp = client.post(
            f"/api/events/{event.slug}/uploads/",
            {"file": file, "nickname": "Гость"},
            HTTP_X_DEVICE_TOKEN="device-1",
        )

    assert resp.status_code == 201
    asset = MediaAsset.objects.get(id=resp.json()["id"])
    assert asset.status == MediaAsset.STATUS_COMPLETED
    assert asset.uploader_nickname == "Гость"
    # Регресс 2026-09-04: event.disk_folder_path без конечного "/" + встык-конкатенация
    # давали "app:/Мероприятия/Тестовое мероприятие<uuid>-photo.jpg" — это ФАЙЛ РЯДОМ
    # с папкой мероприятия внутри "Мероприятия", а не внутри самой папки мероприятия.
    # .startswith(disk_folder_path) один это не ловит (строка та же с любым суффиксом),
    # нужен именно "/" сразу после пути папки.
    assert asset.disk_path.startswith(event.disk_folder_path + "/")
    remainder = asset.disk_path[len(event.disk_folder_path) + 1:]
    assert "/" not in remainder  # файл лежит прямо в папке мероприятия, не глубже
    assert asset.disk_path != f"{event.disk_folder_path}photo.jpg"  # uuid-префикс, см. PLAN.md §5


@pytest.mark.django_db
def test_upload_works_even_when_browser_is_also_logged_in_as_organizer(auth_client, event):
    # Регресс от 2026-09-04: организатор открыл гостевую ссылку на своём мероприятии
    # в ТОМ ЖЕ браузере, где залогинен (обычное дело — сам проверяет свою же ссылку).
    # OrganizerSessionAuthentication подхватывала эту сессию и требовала CSRF-токен,
    # которого гостевая форма никогда не шлёт — 403 на ровном месте. EventUploadView
    # должен полностью игнорировать чужую сессию (authentication_classes = []),
    # а не просто разрешать анонимам через permission_classes.
    mock_provider = MagicMock()
    mock_provider.relay_upload.return_value = UploadResult(success=True, status_code=201)
    file = SimpleUploadedFile("photo.jpg", b"fake-bytes", content_type="image/jpeg")

    with patch("apps.uploads.views.get_default_provider", return_value=mock_provider):
        # auth_client уже несёт валидную cookie сессии организатора, но нарочно НЕ
        # шлём X-CSRFToken — гостевой JS на фронте этого никогда не делает.
        resp = auth_client.post(
            f"/api/events/{event.slug}/uploads/", {"file": file}, HTTP_X_DEVICE_TOKEN="device-1"
        )

    assert resp.status_code == 201


@pytest.mark.django_db
def test_upload_to_inactive_event_404(client, organizer, event):
    event.is_active = False
    event.save(update_fields=["is_active"])
    file = SimpleUploadedFile("photo.jpg", b"fake-bytes", content_type="image/jpeg")
    resp = client.post(
        f"/api/events/{event.slug}/uploads/", {"file": file}, HTTP_X_DEVICE_TOKEN="device-1"
    )
    assert resp.status_code == 404


@pytest.mark.django_db
def test_media_list_requires_owner(auth_client, event):
    MediaAsset.objects.create(
        event=event, disk_path="app:/x", media_type=MediaAsset.MEDIA_PHOTO,
        status=MediaAsset.STATUS_COMPLETED, uploader_nickname="Гость",
    )
    # чужой (неавторизованный, отдельный от auth_client) клиент не видит ленту
    anonymous_client = Client()
    resp = anonymous_client.get(f"/api/events/{event.slug}/media/")
    assert resp.status_code in (401, 403)

    resp = auth_client.get(f"/api/events/{event.slug}/media/")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["preview_url"] == f"/api/events/{event.slug}/media/{data[0]['id']}/preview/"


# --- Общая гостевая лента (§ 2026-09-04): публичный список + redirect-эндпоинты ---

@pytest.mark.django_db
def test_public_media_list_no_auth_needed_and_only_completed(client, event):
    MediaAsset.objects.create(
        event=event, disk_path="app:/done.jpg", media_type=MediaAsset.MEDIA_PHOTO,
        status=MediaAsset.STATUS_COMPLETED, uploader_nickname="Аня",
    )
    MediaAsset.objects.create(
        event=event, disk_path="app:/pending.jpg", media_type=MediaAsset.MEDIA_PHOTO,
        status=MediaAsset.STATUS_PENDING,
    )
    resp = client.get(f"/api/events/{event.slug}/media/public/")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) == 1
    item = data["items"][0]
    assert item["uploader_nickname"] == "Аня"
    assert item["thumb_url"].endswith("/thumb/")
    assert item["open_url"].endswith("/open/")
    assert data["latest_id"] == item["id"]


@pytest.mark.django_db
def test_public_media_list_visible_even_when_event_closed(client, event):
    # Закрытие приёма (is_active=False) — только про НОВЫЕ загрузки, уже собранные
    # кадры остаются просматриваемы (см. docstring EventMediaPublicListView).
    event.is_active = False
    event.save(update_fields=["is_active"])
    MediaAsset.objects.create(
        event=event, disk_path="app:/x.jpg", media_type=MediaAsset.MEDIA_PHOTO, status=MediaAsset.STATUS_COMPLETED
    )
    resp = client.get(f"/api/events/{event.slug}/media/public/")
    assert resp.status_code == 200
    assert len(resp.json()["items"]) == 1


@pytest.mark.django_db
def test_public_media_list_after_id_returns_only_newer(client, event):
    old = MediaAsset.objects.create(
        event=event, disk_path="app:/1.jpg", media_type=MediaAsset.MEDIA_PHOTO, status=MediaAsset.STATUS_COMPLETED
    )
    new = MediaAsset.objects.create(
        event=event, disk_path="app:/2.jpg", media_type=MediaAsset.MEDIA_PHOTO, status=MediaAsset.STATUS_COMPLETED
    )
    resp = client.get(f"/api/events/{event.slug}/media/public/", {"after_id": old.id})
    data = resp.json()
    assert [item["id"] for item in data["items"]] == [new.id]


@pytest.mark.django_db
def test_media_thumb_proxies_bytes_with_auth_on_cdn_request(client, event):
    # Регресс от 2026-09-04: CDN превью Яндекса требует Authorization именно на
    # САМОМ запросе к нему (не только на запросе ссылки у API) — редирект не
    # работает даже для настоящего браузера, только проксирование. Подтверждено
    # эмпирически на реальном http://localhost:3000, см. STATUS.md.
    asset = MediaAsset.objects.create(
        event=event, disk_path="app:/photo.jpg", media_type=MediaAsset.MEDIA_PHOTO, status=MediaAsset.STATUS_COMPLETED
    )
    mock_provider = MagicMock()
    mock_provider.get_preview_url.return_value = "https://downloader.disk.yandex.ru/preview/thumb"
    fake_upstream = MagicMock(status_code=200, content=b"fake-jpeg-bytes", headers={"Content-Type": "image/jpeg"})
    with patch("apps.uploads.views.get_default_provider", return_value=mock_provider), patch(
        "apps.uploads.views.httpx.get", return_value=fake_upstream
    ) as mock_get:
        resp = client.get(f"/api/events/{event.slug}/media/{asset.id}/thumb/")
    assert resp.status_code == 200
    assert resp.content == b"fake-jpeg-bytes"
    assert resp["Content-Type"] == "image/jpeg"
    mock_provider.get_preview_url.assert_called_once_with(event.organizer, asset.disk_path, size="M")
    called_headers = mock_get.call_args.kwargs["headers"]
    assert called_headers["Authorization"] == f"OAuth {event.organizer.access_token}"


@pytest.mark.django_db
def test_media_thumb_retries_on_transient_cdn_403_with_fresh_url(client, event):
    # Обнаружено 2026-09-04 (реальный headless-браузер, реальный http://localhost:3000,
    # реальный Диск): CDN Яндекса иногда 403-ит даже свежевыпущенную ссылку,
    # а следующий (тоже свежий) запрос сразу проходит — природа не установлена,
    # похоже на балансировку между edge-нодами. _proxy_preview должен перевыпустить
    # ссылку (вызвать mint_url заново — НЕ просто повторить тот же URL) и попробовать
    # ещё раз, а не сразу сдаваться.
    asset = MediaAsset.objects.create(
        event=event, disk_path="app:/photo.jpg", media_type=MediaAsset.MEDIA_PHOTO, status=MediaAsset.STATUS_COMPLETED
    )
    mock_provider = MagicMock()
    mock_provider.get_preview_url.side_effect = [
        "https://downloader.disk.yandex.ru/preview/attempt-1",
        "https://downloader.disk.yandex.ru/preview/attempt-2",
    ]
    fail = MagicMock(status_code=403, content=b"", headers={})
    ok = MagicMock(status_code=200, content=b"real-bytes", headers={"Content-Type": "image/jpeg"})
    with patch("apps.uploads.views.get_default_provider", return_value=mock_provider), patch(
        "apps.uploads.views.httpx.get", side_effect=[fail, ok]
    ) as mock_get:
        resp = client.get(f"/api/events/{event.slug}/media/{asset.id}/thumb/")
    assert resp.status_code == 200
    assert resp.content == b"real-bytes"
    assert mock_provider.get_preview_url.call_count == 2  # именно перевыпуск, не повтор той же ссылки
    assert mock_get.call_args_list[0].args[0] == "https://downloader.disk.yandex.ru/preview/attempt-1"
    assert mock_get.call_args_list[1].args[0] == "https://downloader.disk.yandex.ru/preview/attempt-2"


@pytest.mark.django_db
def test_media_thumb_404_after_all_retries_fail(client, event):
    asset = MediaAsset.objects.create(
        event=event, disk_path="app:/photo.jpg", media_type=MediaAsset.MEDIA_PHOTO, status=MediaAsset.STATUS_COMPLETED
    )
    mock_provider = MagicMock()
    mock_provider.get_preview_url.return_value = "https://downloader.disk.yandex.ru/preview/x"
    fail = MagicMock(status_code=403, content=b"", headers={})
    with patch("apps.uploads.views.get_default_provider", return_value=mock_provider), patch(
        "apps.uploads.views.httpx.get", return_value=fail
    ):
        resp = client.get(f"/api/events/{event.slug}/media/{asset.id}/thumb/")
    assert resp.status_code == 404


@pytest.mark.django_db
def test_media_open_photo_proxies_large_preview(client, event):
    asset = MediaAsset.objects.create(
        event=event, disk_path="app:/photo.jpg", media_type=MediaAsset.MEDIA_PHOTO, status=MediaAsset.STATUS_COMPLETED
    )
    mock_provider = MagicMock()
    mock_provider.get_preview_url.return_value = "https://downloader.disk.yandex.ru/preview/big"
    fake_upstream = MagicMock(status_code=200, content=b"fake-big-jpeg", headers={"Content-Type": "image/jpeg"})
    with patch("apps.uploads.views.get_default_provider", return_value=mock_provider), patch(
        "apps.uploads.views.httpx.get", return_value=fake_upstream
    ):
        resp = client.get(f"/api/events/{event.slug}/media/{asset.id}/open/")
    assert resp.status_code == 200
    assert resp.content == b"fake-big-jpeg"
    mock_provider.get_preview_url.assert_called_once_with(event.organizer, asset.disk_path, size="XXXL")


def _fake_stream_client(status_code=200, headers=None, chunks=(b"chunk1", b"chunk2")):
    """httpx.Client().stream(...) — контекстный менеджер, отдающий поточный ответ.
    См. STATUS.md 2026-09-04: видео проксируется потоково (не redirect), потому
    что редирект ловил Referer-based антихотлинк-защиту CDN Яндекса, а не
    отсутствие Authorization — простой заголовок тут не помогает, нужен именно
    server-side fetch, у которого браузерного Referer в принципе не бывает."""
    fake_response = MagicMock(status_code=status_code, headers=headers or {})
    fake_response.iter_bytes.return_value = list(chunks)
    mock_client = MagicMock()
    mock_client.stream.return_value.__enter__.return_value = fake_response
    mock_client.stream.return_value.__exit__.return_value = False
    return mock_client, fake_response


@pytest.mark.django_db
def test_media_open_video_streams_file_url_not_preview(client, event):
    # Регресс от 2026-09-04: видео раньше отдавалось 302-редиректом на прямую
    # ссылку Яндекса — работало в изоляции, но на реальной http://localhost:3000
    # ловило антихотлинк-защиту CDN по Referer странице (не лечится ни
    # referrerpolicy-атрибутом на <video>, ни Authorization-заголовком).
    # Единственный надёжный вариант — сервер сам скачивает и стримит байты
    # (httpx Referer не отправляет вовсе), поэтому теперь проксируем, не редирект.
    asset = MediaAsset.objects.create(
        event=event, disk_path="app:/clip.mov", media_type=MediaAsset.MEDIA_VIDEO, status=MediaAsset.STATUS_COMPLETED
    )
    mock_provider = MagicMock()
    mock_provider.get_file_url.return_value = "https://downloader.disk.yandex.ru/disk/video-file"
    mock_client, _ = _fake_stream_client(headers={"Content-Type": "video/quicktime", "Content-Length": "12"})

    with patch("apps.uploads.views.get_default_provider", return_value=mock_provider), patch(
        "apps.uploads.views.httpx.Client", return_value=mock_client
    ):
        resp = client.get(f"/api/events/{event.slug}/media/{asset.id}/open/")

    assert resp.status_code == 200
    assert b"".join(resp.streaming_content) == b"chunk1chunk2"
    assert resp["Content-Type"] == "video/quicktime"
    mock_provider.get_file_url.assert_called_once_with(event.organizer, asset.disk_path)
    mock_provider.get_preview_url.assert_not_called()
    # Authorization на этот CDN-запрос НЕ нужен (в отличие от превью) — эмпирически
    # подтверждено, см. providers.py get_file_url.
    call_headers = mock_client.stream.call_args.kwargs["headers"]
    assert "Authorization" not in call_headers


@pytest.mark.django_db
def test_media_open_video_forwards_range_header_for_seeking(client, event):
    asset = MediaAsset.objects.create(
        event=event, disk_path="app:/clip.mov", media_type=MediaAsset.MEDIA_VIDEO, status=MediaAsset.STATUS_COMPLETED
    )
    mock_provider = MagicMock()
    mock_provider.get_file_url.return_value = "https://downloader.disk.yandex.ru/disk/video-file"
    mock_client, _ = _fake_stream_client(
        status_code=206, headers={"Content-Type": "video/quicktime", "Content-Range": "bytes 0-1/12"}
    )

    with patch("apps.uploads.views.get_default_provider", return_value=mock_provider), patch(
        "apps.uploads.views.httpx.Client", return_value=mock_client
    ):
        resp = client.get(f"/api/events/{event.slug}/media/{asset.id}/open/", HTTP_RANGE="bytes=0-1")

    assert resp.status_code == 206
    assert resp["Content-Range"] == "bytes 0-1/12"
    call_headers = mock_client.stream.call_args.kwargs["headers"]
    assert call_headers["Range"] == "bytes=0-1"


@pytest.mark.django_db
def test_media_open_video_404_on_upstream_error(client, event):
    asset = MediaAsset.objects.create(
        event=event, disk_path="app:/clip.mov", media_type=MediaAsset.MEDIA_VIDEO, status=MediaAsset.STATUS_COMPLETED
    )
    mock_provider = MagicMock()
    mock_provider.get_file_url.return_value = "https://downloader.disk.yandex.ru/disk/video-file"
    mock_client, _ = _fake_stream_client(status_code=403)

    with patch("apps.uploads.views.get_default_provider", return_value=mock_provider), patch(
        "apps.uploads.views.httpx.Client", return_value=mock_client
    ):
        resp = client.get(f"/api/events/{event.slug}/media/{asset.id}/open/")

    assert resp.status_code == 404


@pytest.mark.django_db
def test_media_thumb_404_for_pending_asset(client, event):
    asset = MediaAsset.objects.create(
        event=event, disk_path="app:/x.jpg", media_type=MediaAsset.MEDIA_PHOTO, status=MediaAsset.STATUS_PENDING
    )
    resp = client.get(f"/api/events/{event.slug}/media/{asset.id}/thumb/")
    assert resp.status_code == 404


def test_get_preview_url_with_size_sends_crop_false(organizer):
    fake_request, calls_params = [], []

    def fake_httpx_request(method, url, headers=None, params=None, **kwargs):
        calls_params.append(params)
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = {"preview": "https://example.test/big"}
        return resp

    with patch("httpx.request", side_effect=fake_httpx_request):
        url = YandexDiskProvider().get_preview_url(organizer, "app:/x.jpg", size="XXXL")

    assert url == "https://example.test/big"
    assert calls_params[0]["preview_size"] == "XXXL"
    assert calls_params[0]["preview_crop"] == "false"


def test_get_file_url_returns_file_field(organizer):
    def fake_httpx_request(method, url, headers=None, params=None, **kwargs):
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = {"file": "https://example.test/original.mov"}
        return resp

    with patch("httpx.request", side_effect=fake_httpx_request):
        url = YandexDiskProvider().get_file_url(organizer, "app:/x.mov")

    assert url == "https://example.test/original.mov"
