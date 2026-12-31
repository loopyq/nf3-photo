import logging
import secrets
from urllib.parse import urlencode

from django.conf import settings
from django.http import HttpResponseRedirect
from django.middleware.csrf import get_token
from django.views import View
from rest_framework.response import Response
from rest_framework.views import APIView

from . import yandex_oauth
from .models import Organizer

logger = logging.getLogger(__name__)

AUTHORIZE_URL = "https://oauth.yandex.ru/authorize"

# Куда на фронте отправлять организатора после логина/ошибки — Next.js ЛК.
FRONTEND_AFTER_LOGIN = settings.PUBLIC_ORIGIN + "/dashboard"
FRONTEND_LOGIN_ERROR = settings.PUBLIC_ORIGIN + "/login?error=yandex_oauth_failed"


class YandexLoginView(View):
    """GET /api/auth/yandex/login/ — редирект на экран согласия Яндекса."""

    def get(self, request):
        state = secrets.token_urlsafe(24)
        request.session["yandex_oauth_state"] = state
        params = {
            "response_type": "code",
            "client_id": settings.YANDEX_OAUTH_CLIENT_ID,
            "redirect_uri": settings.YANDEX_OAUTH_REDIRECT_URI,
            "state": state,
            "force_confirm": "yes",
        }
        return HttpResponseRedirect(f"{AUTHORIZE_URL}?{urlencode(params)}")


class YandexCallbackView(View):
    """GET /api/auth/yandex/callback/ — обмен code на токен, upsert организатора, вход.

    Это единственное место в приложении, где браузер сам, напрямую (не через SSR
    Next.js) обращается к Django — редирект после согласия на Яндексе. Поэтому именно
    здесь, а не в MeView, нужно вызвать get_token(): Set-Cookie с csrftoken на ответе
    любого запроса, сделанного через serverFetch (Node → Django по localhost), оседает
    в Next.js-процессе и до браузера не доходит — MeView вызывается только оттуда."""

    def get(self, request):
        get_token(request)
        error = request.GET.get("error")
        if error:
            logger.warning("Яндекс OAuth вернул ошибку: %s", error)
            return HttpResponseRedirect(FRONTEND_LOGIN_ERROR)

        code = request.GET.get("code")
        state = request.GET.get("state")
        expected_state = request.session.pop("yandex_oauth_state", None)
        if not code or not state or state != expected_state:
            logger.warning("Яндекс OAuth callback: неверный state или отсутствует code")
            return HttpResponseRedirect(FRONTEND_LOGIN_ERROR)

        try:
            token_data = yandex_oauth.exchange_code_for_token(code)
            user_info = yandex_oauth.fetch_user_info(token_data["access_token"])
        except yandex_oauth.YandexOAuthError:
            logger.exception("Ошибка обмена OAuth-кода/получения профиля")
            return HttpResponseRedirect(FRONTEND_LOGIN_ERROR)

        organizer, _created = Organizer.objects.get_or_create(yandex_id=user_info["id"])
        organizer.display_name = user_info.get("display_name") or user_info.get("login", "")
        organizer.email = user_info.get("default_email", "") or ""
        organizer.avatar_url = yandex_oauth.avatar_url_from(user_info)
        organizer.access_token = token_data["access_token"]
        if token_data.get("refresh_token"):
            organizer.refresh_token = token_data["refresh_token"]
        organizer.token_expires_at = yandex_oauth.token_expiry_from(token_data.get("expires_in", 0))
        organizer.token_revoked = False
        organizer.save()

        request.session["organizer_id"] = organizer.id
        return HttpResponseRedirect(FRONTEND_AFTER_LOGIN)


class LogoutView(APIView):
    def post(self, request):
        request.session.flush()
        return Response({"detail": "ok"})


class MeView(APIView):
    """GET /api/auth/me/ — текущий организатор (для ЛК).

    Заодно гарантирует, что браузеру выдан cookie csrftoken (Django выпускает
    его лениво, только когда где-то вызван get_token()) — фронтенд читает этот
    cookie и шлёт его назад в X-CSRFToken на POST/PATCH-запросах."""

    def get(self, request):
        get_token(request)
        organizer = request.user
        return Response(
            {
                "id": organizer.id,
                "display_name": organizer.display_name,
                "avatar_url": organizer.avatar_url,
                "email": organizer.email,
                "disk_reconnect_required": organizer.token_revoked,
            }
        )
