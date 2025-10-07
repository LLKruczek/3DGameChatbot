"""
URL configuration for crawler_app
"""
from django.urls import path
from . import views

app_name = 'crawler_app'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('stats/', views.dashboard_stats, name='dashboard_stats'),
    path('session/<int:session_id>/', views.session_detail, name='session_detail'),
    path('session/<int:session_id>/all-pages/', views.session_all_pages, name='session_all_pages'),
    path('session/<int:session_id>/status/', views.session_status, name='session_status'),
    path('session/<int:session_id>/pages/', views.session_pages, name='session_pages'),
    path('session/<int:session_id>/logs/', views.session_logs, name='session_logs'),
]
