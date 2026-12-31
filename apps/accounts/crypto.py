"""
Шифрование OAuth-токенов организаторов перед записью в БД.
Ключ — TOKEN_ENCRYPTION_KEY из .env (Fernet). См. docs/PLAN.md §9 (Фаза 3):
ключ бэкапится отдельно от дампа БД, иначе шифрование теряет смысл при утечке архива.
"""
from cryptography.fernet import Fernet
from django.conf import settings


def _fernet() -> Fernet:
    return Fernet(settings.TOKEN_ENCRYPTION_KEY.encode())


def encrypt_token(raw: str) -> str:
    if not raw:
        return ""
    return _fernet().encrypt(raw.encode()).decode()


def decrypt_token(encrypted: str) -> str:
    if not encrypted:
        return ""
    return _fernet().decrypt(encrypted.encode()).decode()
