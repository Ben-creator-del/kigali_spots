from django.urls import path

from .views import (
    BusinessOwnerLoginView,
    BusinessOwnerLogoutView,
    BusinessOwnerRegisterView,
)

urlpatterns = [
    path("register/", BusinessOwnerRegisterView.as_view(), name="register"),
    path("login/", BusinessOwnerLoginView.as_view(), name="login"),
    path("logout/", BusinessOwnerLogoutView.as_view(), name="logout"),
]
