from django.db import models
from django.utils import timezone

from .crypto import decrypt_token, encrypt_token


class Organizer(models.Model):
    """Профиль организатора мероприятий. Вход и права на Диск — только через Яндекс OAuth.

    access_token/refresh_token хранятся зашифрованными (Fernet, apps.accounts.crypto) —
    никогда не читать/логировать/отдавать в API-ответах открытым текстом.
    """

    yandex_id = models.CharField(max_length=64, unique=True, db_index=True)
    display_name = models.CharField(max_length=255, blank=True)
    avatar_url = models.URLField(blank=True)
    email = models.EmailField(blank=True)

    _access_token = models.TextField(db_column="access_token", blank=True)
    _refresh_token = models.TextField(db_column="refresh_token", blank=True)
    token_expires_at = models.DateTimeField(null=True, blank=True)
    token_revoked = models.BooleanField(default=False)  # 401 от Яндекса → требует переподключения

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # DRF IsAuthenticated ожидает request.user.is_authenticated — Organizer не наследует
    # django.contrib.auth.User (у нас нет паролей), поэтому даём атрибут явно.
    is_authenticated = True

    class Meta:
        app_label = "accounts"

    def __str__(self):
        return self.display_name or self.yandex_id

    @property
    def access_token(self) -> str:
        return decrypt_token(self._access_token)

    @access_token.setter
    def access_token(self, raw: str):
        self._access_token = encrypt_token(raw)

    @property
    def refresh_token(self) -> str:
        return decrypt_token(self._refresh_token)

    @refresh_token.setter
    def refresh_token(self, raw: str):
        self._refresh_token = encrypt_token(raw)

    @property
    def token_expiring_soon(self) -> bool:
        if not self.token_expires_at:
            return False
        return self.token_expires_at <= timezone.now() + timezone.timedelta(hours=1)
