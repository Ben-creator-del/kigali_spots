from django.urls import path

from .views import IntentDetailView

urlpatterns = [
    path("intent/<slug:slug>/", IntentDetailView.as_view(), name="intent_detail"),
]
