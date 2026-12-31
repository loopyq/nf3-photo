"""
Yandex SmartCaptcha — выбран вместо Cloudflare Turnstile, см. PLAN.md §8
(надёжнее для аудитории в РФ). Ключей ещё нет у пользователя (отдельно от
OAuth-приложения, получаются в smartcaptcha.yandex.cloud) — пока
SMARTCAPTCHA_SERVER_KEY не задан в .env, проверка пропускается с предупреждением
в логах, чтобы не блокировать разработку. Включить перед реальной эксплуатацией.
"""
import logging

import httpx
from django.conf import settings

logger = logging.getLogger(__name__)

VERIFY_URL = "https://smartcaptcha.yandexcloud.net/validate"


def verify_captcha(token: str, ip: str) -> bool:
    if not settings.SMARTCAPTCHA_ENABLED:
        logger.warning("SmartCaptcha не настроена (нет SMARTCAPTCHA_SERVER_KEY) — проверка пропущена")
        return True
    if not token:
        return False
    resp = httpx.post(
        VERIFY_URL,
        data={"secret": settings.SMARTCAPTCHA_SERVER_KEY, "token": token, "ip": ip},
        timeout=10,
    )
    if resp.status_code != 200:
        logger.warning("SmartCaptcha: неожиданный статус %s", resp.status_code)
        return False
    return resp.json().get("status") == "ok"
