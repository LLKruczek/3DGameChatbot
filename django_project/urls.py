"""
URL configuration for django_project project.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from crawler_app.admin import view_session_logs

urlpatterns = [
    path('admin/crawler_app/crawlsession/<int:session_id>/logs/', view_session_logs, name='admin:crawler_app_crawlsession_logs'),
    path('admin/', admin.site.urls),
    path('web_crawler/', include('crawler_app.web_crawler_urls')),
    path('', include('crawler_app.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
