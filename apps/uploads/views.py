import logging
from uuid import uuid4

import httpx
from django.conf import settings
from django.http import Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.events.models import Event

from .models import MediaAsset
from .providers import StorageAuthError, StorageError, StorageQuotaExceeded, get_default_provider
from .ratelimit import RateLimitExceeded, check_upload_rate_limit
from .smartcaptcha import verify_captcha

logger = logging.getLogger(__name__)

# Размер тумбы в общей гостевой ленте — компромисс между чёткостью в сетке и
# трафиком/скоростью при сотнях фото на одной странице у десятков одновременных
# зрителей. См. STATUS.md 2026-09-04.
PUBLIC_GALLERY_THUMB_SIZE = "M"
PUBLIC_GALLERY_LIGHTBOX_SIZE = "XXXL"
# Максимум элементов за один запрос ленты (и первичной загрузки, и при поллинге) —
# см. STATUS.md 2026-09-04: без этого предела при очень активном мероприятии список
# рос бы неограниченно; постраничная подгрузка старых кадров — за рамками MVP.
PUBLIC_GALLERY_PAGE_SIZE = 60


class EventUploadView(APIView):
    """POST /api/events/<slug>/uploads/ — приём файла от гостя и релей в Диск
    организатора. Публичный, без авторизации — см. PLAN.md §2/§4a/§4b:
    прямая загрузка браузера гостя на href Яндекса заблокирована CORS,
    поэтому файл идёт через этот эндпоинт потоком, без сохранения на диск сервера
    (Django пишет во временный файл только на время запроса — FILE_UPLOAD_TEMP_DIR).

    authentication_classes = [] обязателен, не только permission_classes=[AllowAny]:
    иначе, если гость открыл ссылку мероприятия в ТОМ ЖЕ браузере, где уже залогинен
    как организатор (частый случай — сам организатор проверяет свою же ссылку),
    OrganizerSessionAuthentication подхватывает его сессию и требует CSRF-токен,
    которого гостевая форма никогда не шлёт — 403 на ровном месте (см. STATUS.md 2026-09-04)."""

    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, slug):
        event = get_object_or_404(Event, slug=slug, is_active=True)
        ip = request.META.get("REMOTE_ADDR", "")

        device_token = request.headers.get("X-Device-Token", "")[:64]
        if not device_token:
            return Response({"detail": "Отсутствует X-Device-Token"}, status=400)

        try:
            check_upload_rate_limit(device_token, event.id, ip)
        except RateLimitExceeded as exc:
            return Response({"detail": exc.message}, status=429)

        if not verify_captcha(request.data.get("captcha_token", ""), ip):
            return Response({"detail": "Капча не пройдена"}, status=400)

        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            return Response({"detail": "Файл не передан"}, status=400)

        if uploaded_file.size > settings.MAX_UPLOAD_SIZE_BYTES:
            limit_mb = settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)
            return Response({"detail": f"Файл больше {limit_mb} МБ — см. лимит мероприятия"}, status=413)

        content_type = uploaded_file.content_type or "application/octet-stream"
        if content_type not in settings.ALLOWED_UPLOAD_CONTENT_TYPES:
            return Response({"detail": f"Недопустимый тип файла: {content_type}"}, status=415)

        media_type = MediaAsset.MEDIA_VIDEO if content_type.startswith("video/") else MediaAsset.MEDIA_PHOTO
        nickname = (request.data.get("nickname") or "")[:80]

        # uuid-префикс — иначе IMG_1234.jpg от разных гостей конфликтует на Диске. См. PLAN.md §5/§11.
        # Регресс 2026-09-04: create_event_container отдаёт путь БЕЗ конечного "/"
        # (например "app:/Мероприятия/hg"), а тут раньше просто дописывали имя файла
        # встык — получалось "app:/Мероприятия/hg<uuid>-photo.jpg", то есть файл
        # ложился в "Мероприятия" РЯДОМ с папкой мероприятия, а не внутрь нее.
        # rstrip("/") + добавление "/" делает склейку правильной независимо от того,
        # есть ли уже слэш на конце disk_folder_path.
        safe_name = uploaded_file.name.replace("/", "_")[:200]
        disk_path = f"{event.disk_folder_path.rstrip('/')}/{uuid4()}-{safe_name}"

        asset = MediaAsset.objects.create(
            event=event,
            disk_path=disk_path,
            original_filename=uploaded_file.name,
            media_type=media_type,
            status=MediaAsset.STATUS_PENDING,
            uploader_nickname=nickname,
            uploader_device_token=device_token,
            size_bytes=uploaded_file.size,
        )

        provider = get_default_provider()
        try:
            result = provider.relay_upload(event.organizer, disk_path, uploaded_file, content_type)
        except StorageQuotaExceeded:
            self._mark_failed(asset, "Квота Диска организатора исчерпана")
            return Response({"detail": "У организатора закончилось место на Яндекс.Диске"}, status=507)
        except StorageAuthError:
            self._mark_failed(asset, "Токен организатора недействителен")
            return Response(
                {"detail": "Организатору нужно переподключить Яндекс.Диск — попробуйте позже"}, status=503
            )
        except StorageError as exc:
            self._mark_failed(asset, str(exc))
            return Response({"detail": "Не удалось загрузить файл, попробуйте ещё раз"}, status=502)

        if result.success:
            asset.status = MediaAsset.STATUS_COMPLETED
            asset.save(update_fields=["status"])
            return Response({"id": asset.id, "status": "completed"}, status=201)

        self._mark_failed(asset, result.detail)
        return Response({"detail": "Не удалось загрузить файл, попробуйте ещё раз"}, status=502)

    @staticmethod
    def _mark_failed(asset: MediaAsset, detail: str):
        asset.status = MediaAsset.STATUS_FAILED
        asset.error_detail = detail
        asset.save(update_fields=["status", "error_detail"])


class EventMediaListView(APIView):
    """GET /api/events/<slug>/media/ — лента загрузок для ЛК организатора (последние
    первыми). Гостю не видна — требует организатора-владельца (см. PLAN.md §6)."""

    def get(self, request, slug):
        event = get_object_or_404(Event, slug=slug, organizer=request.user)
        assets = event.media_assets.all()[:60]
        data = [
            {
                "id": asset.id,
                "media_type": asset.media_type,
                "status": asset.status,
                "uploader_nickname": asset.uploader_nickname,
                "created_at": asset.created_at,
                "preview_url": (
                    f"/api/events/{slug}/media/{asset.id}/preview/"
                    if asset.status == MediaAsset.STATUS_COMPLETED
                    else None
                ),
            }
            for asset in assets
        ]
        return Response(data)


PREVIEW_PROXY_ATTEMPTS = 2


def _proxy_preview(organizer, mint_url) -> HttpResponse:
    """Общий кусок для организаторского превью, тумбы и фото-открытия в гостевой
    ленте. `mint_url` — callable(), возвращающий свежую подписанную ссылку
    Яндекса (не готовую строку!) — вызывается заново на каждой попытке.

    Обязательно передаём Authorization на САМ CDN-запрос, не только на запрос
    ссылки у API: эмпирически установлено 2026-09-04 (curl + headless-браузер с
    реального http://localhost:3000), без этого заголовка
    `downloader.disk.yandex.ru/preview/...` отвечает 403 ЛЮБОМУ клиенту, включая
    настоящий браузер — это не анти-бот эвристика, это авторизация конкретно на
    этом CDN-пути. Токен организатора нельзя отдавать гостю, поэтому здесь
    ТОЛЬКО проксирование, редирект на этот URL физически не сработает ни у
    одного стороннего клиента.

    Retry с ПЕРЕВЫПУСКОМ ссылки (не повтором той же) — там же обнаружена
    отдельная, судя по всему независимая от токена/свежести перемежающаяся
    флакиность именно на стороне CDN Яндекса (изредка 403 даже на только что
    выпущенную ссылку, при повторном мгновенном запросе — уже 200). Природа не
    установлена (похоже на балансировку между edge-нодами, не на наш код), но
    повтор с новым URL эмпирически помогает — дешёвая, оправданная защита."""
    last_status = None
    for _attempt in range(PREVIEW_PROXY_ATTEMPTS):
        preview_url = mint_url()
        if not preview_url:
            raise Http404
        upstream = httpx.get(preview_url, headers={"Authorization": f"OAuth {organizer.access_token}"}, timeout=15)
        if upstream.status_code == 200:
            return HttpResponse(upstream.content, content_type=upstream.headers.get("Content-Type", "image/jpeg"))
        last_status = upstream.status_code
    logger.warning(
        "_proxy_preview: CDN Яндекса не отдал превью за %s попыток (последний статус %s)",
        PREVIEW_PROXY_ATTEMPTS,
        last_status,
    )
    raise Http404


class EventMediaPreviewView(APIView):
    """GET /api/events/<slug>/media/<id>/preview/ — превью для ленты в ЛК организатора.
    У гостя нет токена Яндекса, поэтому backend проксирует байты сам — единственное
    исключение из "не касаемся байтов", осознанное. Бюджет/кэш — TODO, см. PLAN.md §8."""

    def get(self, request, slug, pk):
        event = get_object_or_404(Event, slug=slug, organizer=request.user)
        asset = get_object_or_404(MediaAsset, pk=pk, event=event, status=MediaAsset.STATUS_COMPLETED)

        provider = get_default_provider()
        return _proxy_preview(event.organizer, lambda: provider.get_preview_url(event.organizer, asset.disk_path))


class EventMediaPublicListView(APIView):
    """GET /api/events/<slug>/media/public/?after_id=<id> — общая лента для страницы
    гостя: последние загрузки ВСЕХ гостей мероприятия, публично, без авторизации.

    Не фильтруем по event.is_active — закрытие приёма (§EventUploadView) касается
    только НОВЫХ загрузок, уже собранные фото должны оставаться доступны для
    просмотра. `after_id` — курсор для поллинга (см. STATUS.md 2026-09-04: свежие
    кадры подхватываются лёгким периодическим опросом с фронта, не WebSocket —
    осознанный выбор под текущую инфраструктуру, gthread-воркеры и без Channels).

    Отдаём только id/тип/время/никнейм и ссылки на НАШИ эндпоинты (thumb/open,
    см. ниже — thumb и фото-open проксируют байты, video-open отдаёт редирект),
    не сырые URL Яндекса — так связка event+id остаётся под контролем бэкенда
    (например, легко добавить бан конкретного кадра в будущем), и подписанные
    ссылки Яндекса не осядут в JSON, который могут закэшировать/переслать."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, slug):
        event = get_object_or_404(Event, slug=slug)
        assets = event.media_assets.filter(status=MediaAsset.STATUS_COMPLETED).order_by("-id")

        after_id = request.query_params.get("after_id")
        if after_id:
            try:
                assets = assets.filter(id__gt=int(after_id))
            except ValueError:
                pass

        assets = list(assets[:PUBLIC_GALLERY_PAGE_SIZE])
        items = [
            {
                "id": asset.id,
                "media_type": asset.media_type,
                "created_at": asset.created_at,
                "uploader_nickname": asset.uploader_nickname,
                "thumb_url": f"/api/events/{slug}/media/{asset.id}/thumb/",
                "open_url": f"/api/events/{slug}/media/{asset.id}/open/",
            }
            for asset in assets
        ]
        return Response({"items": items, "latest_id": assets[0].id if assets else None})


class EventMediaThumbView(APIView):
    """GET /api/events/<slug>/media/<id>/thumb/ — тумба для сетки в общей ленте
    гостя. Публично, без авторизации. Проксирует байты (см. _proxy_preview) —
    редирект здесь не работает: CDN превью Яндекса требует Authorization именно
    на самом запросе к нему, отдать этот заголовок браузеру гостя нельзя
    (это токен организатора). Небольшие тумбы — нагрузка терпимая (в отличие от
    видео, см. EventMediaOpenView), но остаётся кандидатом на кэш при росте
    нагрузки — см. «Известные упрощения» в STATUS.md."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, slug, pk):
        asset = get_object_or_404(
            MediaAsset, pk=pk, event__slug=slug, status=MediaAsset.STATUS_COMPLETED
        )
        provider = get_default_provider()
        organizer = asset.event.organizer
        return _proxy_preview(
            organizer, lambda: provider.get_preview_url(organizer, asset.disk_path, size=PUBLIC_GALLERY_THUMB_SIZE)
        )


class EventMediaOpenView(APIView):
    """GET /api/events/<slug>/media/<id>/open/ — полноразмерный просмотр (лайтбокс).

    Фото — проксируем большое превью Яндекса (см. _proxy_preview, та же причина,
    что и у тумбы — CDN требует Authorization на самом запросе).

    Видео — тоже проксируем (потоково, см. _proxy_video), НЕ redirect. Изначально
    видео отдавалось 302-редиректом на прямую signed-ссылку Яндекса — она
    действительно не требует Authorization-заголовка, но эмпирически обнаружена
    (2026-09-04, реальный браузер на реальном http://localhost:3000) другая, отдельная
    причина 403: антихотлинк-защита CDN Яндекса отклоняет запрос, если браузер
    несёт Referer с чужого домена (наша страница) — а он несёт его ВСЕГДА для
    редиректа, инициированного элементом на странице, независимо от
    `referrerpolicy`-атрибута на <video> (проверено — атрибут физически
    выставлен на элементе, но браузер всё равно шлёт Referer при переходе по
    редиректу; похоже, спека `referrerpolicy` для медиа-элементов в связке с
    редиректом браузерами реализована непоследовательно). httpx на сервере
    Referer не отправляет вовсе — проксирование сайдстепит проблему целиком,
    ценой того, что видео (самое тяжёлое по байтам) снова идёт через наш канал.
    См. STATUS.md 2026-09-04 — полная хронология расследования."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, slug, pk):
        asset = get_object_or_404(
            MediaAsset, pk=pk, event__slug=slug, status=MediaAsset.STATUS_COMPLETED
        )
        provider = get_default_provider()
        organizer = asset.event.organizer
        if asset.media_type == MediaAsset.MEDIA_VIDEO:
            return _proxy_video(request, organizer, provider, asset.disk_path)

        return _proxy_preview(
            organizer, lambda: provider.get_preview_url(organizer, asset.disk_path, size=PUBLIC_GALLERY_LIGHTBOX_SIZE)
        )


def _proxy_video(request, organizer, provider, disk_path: str) -> HttpResponse:
    """Потоковое проксирование видео — без буферизации целого файла в памяти
    (файлы до 500 МБ, см. PLAN.md §1). Пробрасывает Range-заголовок гостя (нужен
    для перемотки в <video>) и статус 206/Content-Range Яндекса как есть."""
    file_url = provider.get_file_url(organizer, disk_path)
    if not file_url:
        raise Http404

    # Authorization на этот CDN-запрос НЕ нужен (в отличие от _proxy_preview) —
    # эмпирически подтверждено: httpx без единого заголовка успешно скачивал
    # `file`-ссылку. Добавляем только Range, если гость его прислал (перемотка).
    upstream_headers = {}
    range_header = request.headers.get("Range")
    if range_header:
        upstream_headers["Range"] = range_header

    # follow_redirects=True обязателен: `file`-ссылка Яндекса сама по себе
    # двухшаговая (downloader.disk.yandex.ru -> storage.yandex.net), httpx по
    # умолчанию редиректы не проходит — без этого каждый запрос получал 302
    # вместо 200/206 и падал в 404 (найдено 2026-09-04 при проверке живого видео).
    client = httpx.Client(follow_redirects=True, timeout=httpx.Timeout(connect=15, read=60, write=60, pool=15))
    upstream_ctx = client.stream("GET", file_url, headers=upstream_headers)
    upstream = upstream_ctx.__enter__()

    if upstream.status_code not in (200, 206):
        upstream_ctx.__exit__(None, None, None)
        client.close()
        raise Http404

    def stream_body():
        try:
            for chunk in upstream.iter_bytes(chunk_size=256 * 1024):
                yield chunk
        finally:
            upstream_ctx.__exit__(None, None, None)
            client.close()

    response = StreamingHttpResponse(
        stream_body(),
        status=upstream.status_code,
        content_type=upstream.headers.get("Content-Type", "video/mp4"),
    )
    for header_name in ("Content-Range", "Accept-Ranges", "Content-Length"):
        if header_name in upstream.headers:
            response[header_name] = upstream.headers[header_name]
    return response
