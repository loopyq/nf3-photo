import pytest

from apps.accounts.models import Organizer


@pytest.fixture
def organizer(db):
    org = Organizer.objects.create(yandex_id="test-yandex-id", display_name="Тестовый организатор")
    org.access_token = "test-access-token"
    org.refresh_token = "test-refresh-token"
    org.save()
    return org


@pytest.fixture
def auth_client(client, organizer):
    session = client.session
    session["organizer_id"] = organizer.id
    session.save()
    return client
