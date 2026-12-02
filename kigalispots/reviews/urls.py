from django.urls import path

from .views import (
    ReviewCreateView,
    ReviewDeleteView,
    ReviewReportCreateView,
    ReviewUpdateView,
)

urlpatterns = [
    path("places/<slug:slug>/reviews/create/", ReviewCreateView.as_view(), name="review_create"),
    path("reviews/<uuid:pk>/edit/", ReviewUpdateView.as_view(), name="review_edit"),
    path("reviews/<uuid:pk>/delete/", ReviewDeleteView.as_view(), name="review_delete"),
    path("reviews/<uuid:pk>/report/", ReviewReportCreateView.as_view(), name="review_report_create"),
]
