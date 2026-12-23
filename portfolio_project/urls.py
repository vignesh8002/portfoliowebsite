"""Root URL configuration for portfolio_project."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path('admin/', admin.site.urls),
    # Browsers and crawlers still probe /favicon.ico; point them at the SVG icon.
    path(
        'favicon.ico',
        RedirectView.as_view(url=f'{settings.STATIC_URL}favicon.svg', permanent=True),
    ),
    path('', include('portfolio.urls')),
]

# Uploaded media and static assets are served by Django only in development.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
