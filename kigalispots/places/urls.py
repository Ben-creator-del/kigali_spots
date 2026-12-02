from django.urls import path

from .views import (
    ContactEventCreateView,
    PlaceDetailView,
    PlaceSearchView,
    SavedPlaceToggleView,
    SavedPlacesView,
    SignalReportCreateView,
    UserCorrectionCreateView,
)

urlpatterns = [
    path("search/", PlaceSearchView.as_view(), name="place_search"),
    path("saved-places/", SavedPlacesView.as_view(), name="saved_places"),
    path("places/<slug:slug>/save/", SavedPlaceToggleView.as_view(), name="saved_place_toggle"),
    path("places/<uuid:pk>/signals/report/", SignalReportCreateView.as_view(), name="signal_report_create"),
    path("places/<slug:slug>/contact-event/", ContactEventCreateView.as_view(), name="contact_event_create"),
    path("places/<slug:slug>/corrections/create/", UserCorrectionCreateView.as_view(), name="correction_create"),
    path("places/<slug:slug>/", PlaceDetailView.as_view(), name="place_detail"),
]
