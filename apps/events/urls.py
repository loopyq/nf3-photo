from django.urls import path

from . import views

urlpatterns = [
    path("", views.EventListCreateView.as_view(), name="event-list-create"),
    path("disk-quota/", views.DiskQuotaView.as_view(), name="disk-quota"),
    path("<slug:slug>/public/", views.EventPublicView.as_view(), name="event-public"),
    path("<slug:slug>/", views.EventDetailView.as_view(), name="event-detail"),
    path("<slug:slug>/qr/", views.EventQRView.as_view(), name="event-qr"),
    path("<slug:slug>/publish/", views.EventPublishView.as_view(), name="event-publish"),
]
