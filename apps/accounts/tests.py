from unittest.mock import patch

import pytest

from .crypto import decrypt_token, encrypt_token
from .models import Organizer


def test_token_roundtrip():
    raw = "y0__super-secret-token"
    encrypted = encrypt_token(raw)
    assert encrypted != raw
    assert decrypt_token(encrypted) == raw


@pytest.mark.django_db
def test_organizer_token_not_stored_plaintext():
    org = Organizer.objects.create(yandex_id="abc")
    org.access_token = "plaintext-token"
    org.save()
    org.refresh_from_db()
    assert org._access_token != "plaintext-token"
    assert org.access_token == "plaintext-token"


@pytest.mark.django_db
def test_oauth_callback_sets_csrf_cookie_for_browser(client):
    """Регресс: get_token() раньше вызывался только в MeView, который дёргает
    Next.js по SSR (Set-Cookie до браузера не доходит) — реальный организатор
    получал 'CSRF cookie not set' при первом же POST. get_token() должен стоять
    именно в колбэке — единственном месте, где отвечаем напрямую браузеру."""
    session = client.session
    session["yandex_oauth_state"] = "test-state"
    session.save()

    with patch("apps.accounts.yandex_oauth.exchange_code_for_token") as mock_exchange, patch(
        "apps.accounts.yandex_oauth.fetch_user_info"
    ) as mock_userinfo:
        mock_exchange.return_value = {"access_token": "tok", "expires_in": 3600}
        mock_userinfo.return_value = {"id": "yandex-123", "display_name": "Тест", "default_avatar_id": None}

        resp = client.get("/api/auth/yandex/callback/?code=abc&state=test-state")

    assert resp.status_code == 302
    assert "csrftoken" in resp.cookies
