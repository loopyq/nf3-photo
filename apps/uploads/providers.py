"""
Абстракция хранилища — см. docs/PLAN.md §10. Единственная реализация на MVP —
YandexDiskProvider. Google Photos подключается позже, не меняя models.py/views.py,
только добавляя вторую реализацию этого интерфейса.

Важно (см. PLAN.md §4a): прямая загрузка из браузера гостя на href Яндекса
заблокирована CORS — relay_upload() поэтому сам ретранслирует байты, вызывающий
код (views.py) передаёт сюда файловый объект гостя, а не отдаёт href наружу.
"""
import dataclasses
import logging
import re
from abc import ABC, abstractmethod

import httpx

logger = logging.getLogger(__name__)

YANDEX_DISK_API = "https://cloud-api.yandex.net/v1/disk"
CHUNK_SIZE = 1024 * 1024  # 1 МБ — размер чанка при ретрансляции в Яндекс
MAX_NAME_COLLISION_ATTEMPTS = 50

# Символы, недопустимые/проблемные в имени папки на Яндекс.Диске — консервативный
# набор (пересечение того, что запрещено в Windows-путях и что ломает наш path-синтаксис
# app:/... , где "/" — разделитель сегментов).
_FORBIDDEN_NAME_CHARS = re.compile(r'[\\/:*?"<>|]')


def sanitize_folder_name(title: str, max_length: int = 120) -> str:
    """Название мероприятия → имя папки на Диске. См. STATUS.md 2026-09-04:
    организатор ожидает увидеть на Диске папку с тем же названием, что ввёл на
    сайте — не случайный slug (slug остаётся только в публичной ссылке)."""
    cleaned = _FORBIDDEN_NAME_CHARS.sub("", title).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    cleaned = cleaned[:max_length].strip()
    return cleaned or "Мероприятие"


class StorageError(Exception):
    """Базовая ошибка провайдера хранилища."""


class StorageAuthError(StorageError):
    """Токен организатора недействителен/отозван — 401 от провайдера."""


class StorageQuotaExceeded(StorageError):
    """На Диске организатора кончилось место (507 Insufficient Storage)."""


class StorageQuotaUnavailable(StorageError):
    """Провайдер не может отдать общую квоту Диска. Обнаружено 2026-09-04 на проде:
    GET /v1/disk (весь Диск — used_space/total_space) отдаёт 403 под токеном со
    scope cloud_api:disk.app_folder — этот scope сознательно не даёт видеть ничего
    за пределами папки приложения, включая общую квоту. Не баг конкретного запроса,
    ограничение самого scope — см. docs/STATUS.md."""


@dataclasses.dataclass
class UploadResult:
    success: bool
    status_code: int
    detail: str = ""


@dataclasses.dataclass
class QuotaInfo:
    used_bytes: int
    total_bytes: int

    @property
    def available_bytes(self) -> int:
        return max(self.total_bytes - self.used_bytes, 0)


class StorageProvider(ABC):
    @abstractmethod
    def create_event_container(self, organizer, title: str) -> str:
        """Создать папку мероприятия с именем на основе `title` — организатор должен
        видеть на Диске папку, названную так же, как мероприятие на сайте (см.
        STATUS.md 2026-09-04). При коллизии имён (два мероприятия с одинаковым
        названием) добавляет короткий дизамбигуатор, а не сливает их в одну папку.
        Возвращает итоговый path (может отличаться от "чистого" имени при коллизии)."""

    @abstractmethod
    def publish_container(self, organizer, path: str) -> str | None:
        """Опубликовать папку одной ссылкой. None, если провайдер это не поддерживает."""

    @abstractmethod
    def relay_upload(self, organizer, path: str, file_obj, content_type: str) -> UploadResult:
        """Принять файловый объект (уже на диске сервера временно, см. views.py) и
        перегнать его в хранилище организатора чанками, не буферизуя целиком в памяти."""

    @abstractmethod
    def get_preview_url(self, organizer, path: str, size: str | None = None) -> str | None:
        """URL превью ресурса. `size` — необязательный размер стороны Яндекса
        (например "M" для тумбы в сетке, "XXXL" для полноэкранного просмотра);
        без него — дефолтный маленький превью, как использовалось изначально
        (ЛК организатора). См. PLAN.md §10 — для Google Photos может не
        реализовываться в рамках appendonly-скоупа, тогда возвращать None."""

    @abstractmethod
    def get_file_url(self, organizer, path: str) -> str | None:
        """Прямая (подписанная, недолговечная) ссылка на скачивание оригинала —
        для видео (превью на них Яндекс не всегда даёт) и полноразмерного просмотра.
        См. STATUS.md 2026-09-04: подтверждено эмпирически (headless-браузер), что
        <video src> проигрывает эту ссылку инлайн несмотря на
        Content-Disposition: attachment в ответе Яндекса."""

    @abstractmethod
    def get_quota(self, organizer) -> QuotaInfo:
        ...

    @abstractmethod
    def delete_container(self, organizer, path: str) -> None:
        """Безвозвратно удалить папку мероприятия со всем содержимым. Идемпотентно —
        отсутствие папки (уже удалена/никогда не создавалась, см. §9 плана про
        "warning: папка не создана") не ошибка."""


class YandexDiskProvider(StorageProvider):
    def _headers(self, organizer) -> dict:
        return {"Authorization": f"OAuth {organizer.access_token}"}

    def _request(self, organizer, method: str, url_path: str, **kwargs) -> httpx.Response:
        resp = httpx.request(
            method, f"{YANDEX_DISK_API}{url_path}", headers=self._headers(organizer), timeout=20, **kwargs
        )
        if resp.status_code == 401:
            raise StorageAuthError("Токен Яндекс.Диска недействителен — организатору нужно переподключить Диск")
        return resp

    def _mkdir(self, organizer, path: str) -> httpx.Response:
        return self._request(organizer, "PUT", "/resources", params={"path": path})

    def create_event_container(self, organizer, title: str) -> str:
        # Родительская папка — идемпотентно, 409 (уже есть) это не ошибка.
        parent = "app:/Мероприятия"
        resp = self._mkdir(organizer, parent)
        if resp.status_code not in (201, 409):
            raise StorageError(f"Не удалось создать родительскую папку: {resp.status_code} {resp.text}")

        base_name = sanitize_folder_name(title)
        name = base_name
        for attempt in range(1, MAX_NAME_COLLISION_ATTEMPTS + 1):
            path = f"{parent}/{name}"
            resp = self._mkdir(organizer, path)
            if resp.status_code == 201:
                return path
            if resp.status_code != 409:
                raise StorageError(f"Не удалось создать папку мероприятия: {resp.status_code} {resp.text}")
            # 409 — папка с таким именем уже существует (другое мероприятие с тем же
            # названием). Не переиспользуем её (иначе фото разных мероприятий
            # смешаются в одной папке) — пробуем следующее имя с суффиксом.
            name = f"{base_name} ({attempt + 1})"
        raise StorageError(f"Не удалось подобрать свободное имя папки для «{title}»")

    def publish_container(self, organizer, path: str) -> str | None:
        resp = self._request(organizer, "PUT", "/resources/publish", params={"path": path})
        if resp.status_code not in (200, 202):
            logger.info("publish_container: публикация недоступна (%s) для %s", resp.status_code, path)
            return None
        info = self._request(organizer, "GET", "/resources", params={"path": path, "fields": "public_url"})
        if info.status_code == 200:
            return info.json().get("public_url")
        return None

    def _get_upload_href(self, organizer, path: str) -> str:
        resp = self._request(
            organizer, "GET", "/resources/upload", params={"path": path, "overwrite": "false"}
        )
        if resp.status_code == 507:
            raise StorageQuotaExceeded("На Яндекс.Диске организатора закончилось место")
        if resp.status_code != 200:
            raise StorageError(f"Не удалось получить upload-ссылку: {resp.status_code} {resp.text}")
        return resp.json()["href"]

    @staticmethod
    def _iter_file(file_obj):
        file_obj.seek(0)
        while True:
            chunk = file_obj.read(CHUNK_SIZE)
            if not chunk:
                break
            yield chunk

    def relay_upload(self, organizer, path: str, file_obj, content_type: str) -> UploadResult:
        href = self._get_upload_href(organizer, path)
        # Отдельный клиент с большим read/write timeout — большой файл на слабом
        # Wi-Fi площадки может передаваться минутами. См. PLAN.md §4b про воркеры.
        timeout = httpx.Timeout(connect=15, read=300, write=300, pool=15)
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.put(href, content=self._iter_file(file_obj))
        except httpx.TimeoutException as exc:
            return UploadResult(success=False, status_code=0, detail=f"Таймаут при загрузке: {exc}")
        except httpx.HTTPError as exc:
            return UploadResult(success=False, status_code=0, detail=str(exc))

        if resp.status_code == 507:
            raise StorageQuotaExceeded("На Яндекс.Диске организатора закончилось место")
        success = resp.status_code in (201, 202)
        return UploadResult(success=success, status_code=resp.status_code, detail=resp.text if not success else "")

    def get_preview_url(self, organizer, path: str, size: str | None = None) -> str | None:
        params = {"path": path, "fields": "preview"}
        if size:
            # preview_crop=false — не обрезать в квадрат при увеличенном размере
            # (для лайтбокса важны исходные пропорции фото, для тумбы 1:1 в сетке
            # обрезка, наоборот, нужна — там size не передаётся, см. дефолт).
            params["preview_size"] = size
            params["preview_crop"] = "false"
        resp = self._request(organizer, "GET", "/resources", params=params)
        if resp.status_code != 200:
            return None
        return resp.json().get("preview")

    def get_file_url(self, organizer, path: str) -> str | None:
        resp = self._request(organizer, "GET", "/resources", params={"path": path, "fields": "file"})
        if resp.status_code != 200:
            return None
        return resp.json().get("file")

    def get_quota(self, organizer) -> QuotaInfo:
        resp = self._request(organizer, "GET", "")
        if resp.status_code == 403:
            raise StorageQuotaUnavailable("Yandex вернул 403 на GET /v1/disk под app_folder-scope")
        if resp.status_code != 200:
            raise StorageError(f"Не удалось получить квоту Диска: {resp.status_code}")
        data = resp.json()
        return QuotaInfo(used_bytes=data.get("used_space", 0), total_bytes=data.get("total_space", 0))

    def delete_container(self, organizer, path: str) -> None:
        # permanently=true — безвозвратно, минуя Корзину. Осознанный выбор: пользователь
        # прямо просил "чтобы на диске тоже удалялись" — обычное удаление (в Корзину)
        # оставило бы файлы физически лежать и занимать место, что противоречит цели
        # удаления мероприятия. Подтверждение перед необратимым действием — на нашей
        # стороне (диалог на фронте, см. STATUS.md 2026-09-04), Яндекс дополнительно
        # не спрашивает.
        resp = self._request(organizer, "DELETE", "/resources", params={"path": path, "permanently": "true"})
        # 204 — удалено сразу; 202 — Яндекс выполняет удаление асинхронно (обычно для
        # больших папок, см. прецедент с MOVE в STATUS.md 2026-09-04) — не ждём операцию
        # синхронно (это HTTP-запрос гостя/организатора, не фоновая задача), UI сразу
        # считает мероприятие удалённым; 404 — папки и так уже нет, тоже успех (идемпотентно).
        if resp.status_code not in (202, 204, 404):
            raise StorageError(f"Не удалось удалить папку мероприятия: {resp.status_code} {resp.text}")


def get_default_provider() -> StorageProvider:
    # Единственный провайдер на MVP. Когда появится Google Photos — выбор
    # провайдера по Event.storage_provider (поле ещё не заведено, см. PLAN.md §10).
    return YandexDiskProvider()
