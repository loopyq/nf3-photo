from django.urls import path

from . import views

urlpatterns = [
    path("events/<slug:slug>/uploads/", views.EventUploadView.as_view(), name="event-upload"),
    path("events/<slug:slug>/media/", views.EventMediaListView.as_view(), name="event-media-list"),
    path(
        "events/<slug:slug>/media/<int:pk>/preview/",
        views.EventMediaPreviewView.as_view(),
        name="event-media-preview",
    ),
    path(
        "events/<slug:slug>/media/public/",
        views.EventMediaPublicListView.as_view(),
        name="event-media-public-list",
    ),
    path(
        "events/<slug:slug>/media/<int:pk>/thumb/",
        views.EventMediaThumbView.as_view(),
        name="event-media-thumb",
    ),
    path(
        "events/<slug:slug>/media/<int:pk>/open/",
        views.EventMediaOpenView.as_view(),
        name="event-media-open",
    ),
]
