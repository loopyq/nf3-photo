"""
Rate-limit по связке device_token+event, а не по IP — на площадке мероприятия у
сотни гостей часто один внешний IP (NAT/Wi-Fi роутер). По IP — отдельный, заметно
более щедрый потолок, только как защита от откровенного флуда. См. PLAN.md §8.
"""
from django.conf import settings
from django.core.cache import cache


class RateLimitExceeded(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


def _hit(key: str, limit: int, window_seconds: int) -> int:
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=window_seconds)
        count = 1
    return count


def check_upload_rate_limit(device_token: str, event_id: int, ip: str) -> None:
    device_limit, device_window = settings.RATELIMIT_DEVICE_PER_EVENT
    ip_limit, ip_window = settings.RATELIMIT_IP_GLOBAL

    device_key = f"rl:device:{device_token}:{event_id}"
    if _hit(device_key, device_limit, device_window) > device_limit:
        raise RateLimitExceeded("Слишком много загрузок с этого устройства для этого мероприятия — попробуйте позже")

    ip_key = f"rl:ip:{ip}"
    if _hit(ip_key, ip_limit, ip_window) > ip_limit:
        raise RateLimitExceeded("Слишком много загрузок с этой сети — попробуйте позже")
