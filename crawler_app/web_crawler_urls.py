"""
URL configuration for web_crawler namespace
"""
from django.urls import path
from . import views

app_name = 'web_crawler'

urlpatterns = [
    path('admin/', views.admin_web_crawler, name='admin_web_crawler'),
    path('start-crawl/', views.start_crawl, name='start_crawl'),
]
