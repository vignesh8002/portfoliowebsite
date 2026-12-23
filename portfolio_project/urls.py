"""Root URL configuration for portfolio_project."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from portfolio import views as portfolio_views

urlpatterns = [
    # SEO infrastructure (explicit paths before the catch-all app include).
    path('robots.txt', portfolio_views.robots_txt, name='robots'),
    path('sitemap.xml', portfolio_views.sitemap_xml, name='sitemap'),
    path('dashboard/', include('portfolio.dashboard_urls')),
    path('admin/', admin.site.urls),
    # Browsers and crawlers still probe /favicon.ico; point them at the SVG icon.
    path(
        'favicon.ico',
        RedirectView.as_view(url=f'{settings.STATIC_URL}favicon.svg', permanent=True),
    ),
    path('', include('portfolio.urls')),
]

handler404 = portfolio_views.page_not_found
handler500 = portfolio_views.server_error

# Uploaded media and static assets are served by Django only in development.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
