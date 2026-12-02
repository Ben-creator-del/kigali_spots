"""
Root URL configuration for KigaliSpots.

Order matters: ``businesses.urls`` is included before ``places.urls`` because it
owns ``places/create/`` and ``places/<slug>/edit/``, which must be matched
before the public ``places/<slug>/`` detail route.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "KigaliSpots Admin"
admin.site.site_title = "KigaliSpots Admin"
admin.site.index_title = "Manage KigaliSpots"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("", include("accounts.urls")),
    path("", include("businesses.urls")),
    path("", include("reviews.urls")),
    path("", include("places.urls")),
    path("", include("intents.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
