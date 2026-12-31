"""
Организатор — не django.contrib.auth.User, а отдельная модель (см. models.Organizer).
Аутентификация в DRF — по Django-сессии, куда при логине кладём organizer_id.

Важно: DRF по умолчанию проверяет CSRF на сессионной авторизации только внутри
rest_framework.authentication.SessionAuthentication — наш класс не наследует её
(другой источник пользователя), поэтому CSRF-проверку нужно вызывать явно, иначе
POST/PATCH от организатора (создание мероприятия и т.п.) останутся без защиты от CSRF.
"""
from rest_framework.authentication import BaseAuthentication, CSRFCheck
from rest_framework.exceptions import PermissionDenied

from .models import Organizer


class OrganizerSessionAuthentication(BaseAuthentication):
    def authenticate(self, request):
        organizer_id = request.session.get("organizer_id")
        if not organizer_id:
            return None
        try:
            organizer = Organizer.objects.get(pk=organizer_id)
        except Organizer.DoesNotExist:
            return None
        self.enforce_csrf(request)
        return (organizer, None)

    def enforce_csrf(self, request):
        check = CSRFCheck(lambda r: None)
        check.process_request(request)
        reason = check.process_view(request, None, (), {})
        if reason:
            raise PermissionDenied(f"CSRF-проверка не пройдена: {reason}")
