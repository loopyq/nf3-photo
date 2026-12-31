from django.urls import path

from . import views

urlpatterns = [
    path("yandex/login/", views.YandexLoginView.as_view(), name="yandex-login"),
    path("yandex/callback/", views.YandexCallbackView.as_view(), name="yandex-callback"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("me/", views.MeView.as_view(), name="me"),
]
