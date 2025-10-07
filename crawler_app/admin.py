from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse, path
from django.utils.safestring import mark_safe
from django.shortcuts import render
from django.http import JsonResponse
import os
import json
from django.conf import settings
from .models import CrawlSession, CrawledPage


@admin.register(CrawlSession)
class CrawlSessionAdmin(admin.ModelAdmin):
    list_display = ['name', 'base_url', 'status', 'pages_crawled', 'started_at', 'completed_at', 'view_logs']
    list_filter = ['status', 'created_at']
    search_fields = ['name', 'base_url']
    readonly_fields = ['created_at', 'updated_at', 'started_at', 'completed_at', 'pages_crawled', 'total_links_discovered']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'base_url', 'max_pages', 'delay')
        }),
        ('Status', {
            'fields': ('status', 'pages_crawled', 'total_links_discovered', 'error_message')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'started_at', 'completed_at')
        }),
    )
    
    actions = ['start_crawl_action']
    
    def start_crawl_action(self, request, queryset):
        """Admin action to start crawling"""
        from .tasks import start_crawl_task
        
        for session in queryset:
            if session.status == 'pending':
                start_crawl_task.delay(session.id)
                self.message_user(request, f"Started crawl for session: {session.name}")
            else:
                self.message_user(request, f"Cannot start crawl for session: {session.name} (status: {session.status})", level='WARNING')
    
    start_crawl_action.short_description = "Start selected crawls"
    
    def view_logs(self, obj):
        """Link to view session logs"""
        if obj.status in ['running', 'completed', 'failed']:
            return format_html(
                '<a href="/admin/crawler_app/crawlsession/{}/logs/" target="_blank">View Logs</a>',
                obj.pk
            )
        return "No logs available"
    view_logs.short_description = "Logs"


@admin.register(CrawledPage)
class CrawledPageAdmin(admin.ModelAdmin):
    list_display = ['title', 'url', 'session', 'crawled_at', 'file_size_display']
    list_filter = ['session', 'crawled_at']
    search_fields = ['title', 'url', 'session__name']
    readonly_fields = ['crawled_at', 'html_content_preview', 'metadata_display']
    
    def file_size_display(self, obj):
        """Display file size in human readable format"""
        size = obj.get_file_size()
        if size < 1024:
            return f"{size} B"
        elif size < 1024 * 1024:
            return f"{size / 1024:.1f} KB"
        else:
            return f"{size / (1024 * 1024):.1f} MB"
    file_size_display.short_description = "File Size"
    
    def html_content_preview(self, obj):
        """Show a preview of the HTML content"""
        preview = obj.html_content[:500] + "..." if len(obj.html_content) > 500 else obj.html_content
        return format_html('<pre style="max-height: 200px; overflow-y: auto;">{}</pre>', preview)
    html_content_preview.short_description = "HTML Content Preview"
    
    def metadata_display(self, obj):
        """Display metadata in a readable format"""
        return format_html('<pre>{}</pre>', json.dumps(obj.metadata, indent=2))
    metadata_display.short_description = "Metadata"
    
    fieldsets = (
        ('Page Information', {
            'fields': ('session', 'url', 'title', 'file_path', 'crawled_at')
        }),
        ('Content', {
            'fields': ('html_content_preview',)
        }),
        ('Metadata', {
            'fields': ('metadata_display',)
        }),
    )




# Custom admin view for logs
def view_session_logs(request, session_id):
    """Custom admin view to display session logs"""
    from django.shortcuts import get_object_or_404
    from datetime import datetime
    
    session = get_object_or_404(CrawlSession, id=session_id)
    logs = []
    
    try:
        log_file = os.path.join(settings.BASE_DIR, 'logs', f'session_{session_id}.log')
        
        if os.path.exists(log_file):
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # Parse log entries
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                    
                try:
                    if line.startswith('[') and ']' in line:
                        end_bracket = line.find(']')
                        timestamp_str = line[1:end_bracket]
                        remaining = line[end_bracket + 1:].strip()
                        
                        if ': ' in remaining:
                            level, message = remaining.split(': ', 1)
                        else:
                            level = 'INFO'
                            message = remaining
                        
                        try:
                            timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S')
                        except ValueError:
                            timestamp = datetime.now()
                        
                        logs.append({
                            'timestamp': timestamp,
                            'level': level.strip(),
                            'message': message.strip()
                        })
                except Exception:
                    logs.append({
                        'timestamp': datetime.now(),
                        'level': 'INFO',
                        'message': line
                    })
    except Exception as e:
        pass
    
    context = {
        'session': session,
        'logs': logs,
        'title': 'Crawl Session Logs',
    }
    return render(request, 'admin/crawler_app/crawlsession/logs.html', context)

# Customize admin site
admin.site.site_header = "Django Crawler Admin"
admin.site.site_title = "Crawler Admin"
admin.site.index_title = "Data Ingestion & Monitoring"
