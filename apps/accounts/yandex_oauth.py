"""
Обмен кода на токен и данные профиля через Яндекс OAuth.
Отдельно от apps/uploads/providers.py (там — Яндекс.Диск API), это два разных API Яндекса.
"""
from datetime import timedelta

import httpx
from django.conf import settings
from django.utils import timezone

OAUTH_TOKEN_URL = "https://oauth.yandex.ru/token"
USER_INFO_URL = "https://login.yandex.ru/info"


class YandexOAuthError(Exception):
    pass


def exchange_code_for_token(code: str) -> dict:
    resp = httpx.post(
        OAUTH_TOKEN_URL,
        data={
            "grant_type": "authorization_code",
            "code": code,
            "client_id": settings.YANDEX_OAUTH_CLIENT_ID,
            "client_secret": settings.YANDEX_OAUTH_CLIENT_SECRET,
        },
        timeout=15,
    )
    if resp.status_code != 200:
        raise YandexOAuthError(f"Не удалось обменять code на токен: {resp.status_code} {resp.text}")
    return resp.json()


def refresh_access_token(refresh_token: str) -> dict:
    resp = httpx.post(
        OAUTH_TOKEN_URL,
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": settings.YANDEX_OAUTH_CLIENT_ID,
            "client_secret": settings.YANDEX_OAUTH_CLIENT_SECRET,
        },
        timeout=15,
    )
    if resp.status_code != 200:
        raise YandexOAuthError(f"Не удалось обновить токен: {resp.status_code} {resp.text}")
    return resp.json()


def fetch_user_info(access_token: str) -> dict:
    resp = httpx.get(
        USER_INFO_URL,
        headers={"Authorization": f"OAuth {access_token}"},
        params={"format": "json"},
        timeout=15,
    )
    if resp.status_code != 200:
        raise YandexOAuthError(f"Не удалось получить профиль: {resp.status_code} {resp.text}")
    return resp.json()


def token_expiry_from(expires_in_seconds: int):
    return timezone.now() + timedelta(seconds=int(expires_in_seconds))


def avatar_url_from(user_info: dict) -> str:
    avatar_id = user_info.get("default_avatar_id")
    if not avatar_id or user_info.get("is_avatar_empty"):
        return ""
    return f"https://avatars.yandex.net/get-yapic/{avatar_id}/islands-200"
