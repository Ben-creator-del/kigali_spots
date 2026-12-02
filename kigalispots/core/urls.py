from django.urls import path

from .views import CategoriesView, HomeView

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("categories/", CategoriesView.as_view(), name="categories"),
]
