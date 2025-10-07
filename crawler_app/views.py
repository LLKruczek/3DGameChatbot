"""
Views for the crawler app
"""
import os
import json
from datetime import datetime
from typing import Dict, Any

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.http import JsonResponse, HttpRequest, HttpResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.conf import settings
from django.core.paginator import Paginator

from .models import CrawlSession, CrawledPage
from .tasks import start_crawl_task


def dashboard(request: HttpRequest) -> HttpResponse:
    """Main dashboard view"""
    sessions = CrawlSession.objects.all()[:10]  # Show last 10 sessions
    total_pages = CrawledPage.objects.count()
    total_sessions = CrawlSession.objects.count()
    active_sessions = CrawlSession.objects.filter(status='running').count()
    
    context = {
        'sessions': sessions,
        'total_pages': total_pages,
        'total_sessions': total_sessions,
        'active_sessions': active_sessions,
    }
    return render(request, 'crawler_app/dashboard.html', context)


def start_crawl(request: HttpRequest) -> HttpResponse:
    """Start a new crawl session"""
    if request.method == 'POST':
        name = request.POST.get('name', '')
        base_url = request.POST.get('base_url', 'https://www.cs.iusb.edu/')
        max_pages = int(request.POST.get('max_pages', 50))
        delay = float(request.POST.get('delay', 2.0))
        
        if not name:
            name = f"Crawl {base_url} - {timezone.now().strftime('%Y-%m-%d %H:%M')}"
        
        # Delete previous sessions with the same base URL to ensure fresh crawl
        previous_sessions = CrawlSession.objects.filter(base_url=base_url)
        deleted_count = 0
        if previous_sessions.exists():
            deleted_count = previous_sessions.count()
            previous_sessions.delete()
            print(f"Deleted {deleted_count} previous session(s) with base URL: {base_url}")
        
        # Create new session
        session = CrawlSession.objects.create(
            name=name,
            base_url=base_url,
            max_pages=max_pages,
            delay=delay
        )
        
        # Start crawl task
        start_crawl_task.delay(session.id)
        
        # Prepare success message
        if deleted_count > 0:
            success_message = f'Crawl session "{session.name}" started successfully! (Cleared {deleted_count} previous session(s) with the same URL)'
        else:
            success_message = f'Crawl session "{session.name}" started successfully!'
        
        # Check if this is an AJAX request
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'session_id': session.id,
                'session_url': f'/session/{session.id}/',
                'message': success_message
            })
        else:
            messages.success(request, success_message)
            return redirect('crawler_app:session_detail', session_id=session.id)
    
    return render(request, 'crawler_app/start_crawl.html')


def session_detail(request: HttpRequest, session_id: int) -> HttpResponse:
    """Detail view for a crawl session"""
    session = get_object_or_404(CrawlSession, id=session_id)
    pages = session.pages.all().order_by('-crawled_at')[:20]  # Show 20 newest pages
    
    # Read logs from file instead of database
    logs = []
    try:
        log_file = os.path.join(settings.BASE_DIR, 'logs', f'session_{session_id}.log')
        
        if os.path.exists(log_file):
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                
            # Get last 20 lines and reverse them to show newest first
            recent_lines = lines[-20:] if len(lines) > 20 else lines
            recent_lines.reverse()  # Show newest first
            
            for line in recent_lines:
                line = line.strip()
                if not line:
                    continue
                    
                # Parse log entry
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
                        
                        # Create a simple log object for template compatibility
                        class LogEntry:
                            def __init__(self, level, message, timestamp):
                                self.level = level
                                self.message = message
                                self.timestamp = timestamp
                        
                        logs.append(LogEntry(level.strip(), message.strip(), timestamp))
                except Exception:
                    # If parsing fails, create a basic entry
                    class LogEntry:
                        def __init__(self, level, message, timestamp):
                            self.level = level
                            self.message = message
                            self.timestamp = timestamp
                    
                    logs.append(LogEntry('INFO', line, datetime.now()))
    except Exception as e:
        # If file reading fails, logs will be empty
        pass
    
    context = {
        'session': session,
        'pages': pages,
        'logs': logs,
    }
    return render(request, 'crawler_app/session_detail.html', context)


@require_http_methods(["GET"])
def session_status(request, session_id):
    """API endpoint to get session status"""
    session = get_object_or_404(CrawlSession, id=session_id)
    
    return JsonResponse({
        'id': session.id,
        'name': session.name,
        'status': session.status,
        'base_url': session.base_url,
        'max_pages': session.max_pages,
        'pages_crawled': session.pages_crawled,
        'total_links_discovered': session.total_links_discovered,
        'started_at': session.started_at.isoformat() if session.started_at else None,
        'completed_at': session.completed_at.isoformat() if session.completed_at else None,
        'error_message': session.error_message,
    })


@require_http_methods(["GET"])
def session_pages(request, session_id):
    """API endpoint to get session crawled pages"""
    session = get_object_or_404(CrawlSession, id=session_id)
    pages = session.pages.all().order_by('-crawled_at')[:20]  # Get 20 newest pages
    
    pages_data = []
    for page in pages:
        file_size = page.get_file_size()
        # Format file size
        if file_size < 1024:
            file_size_formatted = f"{file_size} B"
        elif file_size < 1024 * 1024:
            file_size_formatted = f"{file_size / 1024:.1f} KB"
        else:
            file_size_formatted = f"{file_size / (1024 * 1024):.1f} MB"
        
        pages_data.append({
            'id': page.id,
            'title': page.title,
            'url': page.url,
            'crawled_at': page.crawled_at.isoformat(),
            'file_size': file_size,
            'file_size_formatted': file_size_formatted,
        })
    
    return JsonResponse(pages_data, safe=False)


@require_http_methods(["GET"])
def session_logs(request, session_id):
    """API endpoint to get session logs from file"""
    session = get_object_or_404(CrawlSession, id=session_id)
    
    try:
        # Path to session log file
        log_file = os.path.join(settings.BASE_DIR, 'logs', f'session_{session_id}.log')
        
        logs_data = []
        
        if os.path.exists(log_file):
            # Read log file and parse entries
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                
            # Get last 50 lines and reverse them to show newest first
            recent_lines = lines[-50:] if len(lines) > 50 else lines
            recent_lines.reverse()  # Show newest first
            
            for line in recent_lines:
                line = line.strip()
                if not line:
                    continue
                    
                # Parse log entry format: [timestamp] level: message
                try:
                    if line.startswith('[') and ']' in line:
                        # Extract timestamp
                        end_bracket = line.find(']')
                        timestamp_str = line[1:end_bracket]
                        
                        # Extract level and message
                        remaining = line[end_bracket + 1:].strip()
                        if ': ' in remaining:
                            level, message = remaining.split(': ', 1)
                            level = level.strip()
                            message = message.strip()
                        else:
                            level = 'INFO'
                            message = remaining
                        
                        # Parse timestamp
                        try:
                            timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S')
                        except ValueError:
                            timestamp = datetime.now()
                        
                        logs_data.append({
                            'level': level,
                            'message': message,
                            'timestamp': timestamp.isoformat(),
                        })
                except Exception as e:
                    # If parsing fails, create a basic entry
                    logs_data.append({
                        'level': 'INFO',
                        'message': line,
                        'timestamp': datetime.now().isoformat(),
                    })
        
        return JsonResponse(logs_data, safe=False)
        
    except Exception as e:
        return JsonResponse({'error': f'Failed to read log file: {str(e)}'}, status=500)


def admin_web_crawler(request):
    """Admin-style web crawler interface"""
    sessions = CrawlSession.objects.all()[:20]  # Show last 20 sessions
    total_pages = CrawledPage.objects.count()
    total_sessions = CrawlSession.objects.count()
    active_sessions = CrawlSession.objects.filter(status='running').count()
    
    context = {
        'sessions': sessions,
        'total_pages': total_pages,
        'total_sessions': total_sessions,
        'active_sessions': active_sessions,
    }
    return render(request, 'crawler_app/admin_web_crawler.html', context)


@require_http_methods(["GET"])
def dashboard_stats(request):
    """API endpoint to get dashboard statistics"""
    total_pages = CrawledPage.objects.count()
    total_sessions = CrawlSession.objects.count()
    active_sessions = CrawlSession.objects.filter(status='running').count()
    
    return JsonResponse({
        'total_pages': total_pages,
        'total_sessions': total_sessions,
        'active_sessions': active_sessions,
    })


def session_all_pages(request: HttpRequest, session_id: int) -> HttpResponse:
    """View to display all crawled pages for a session"""
    session = get_object_or_404(CrawlSession, id=session_id)
    pages = session.pages.all().order_by('-crawled_at')  # Show newest first
    
    # Pagination
    paginator = Paginator(pages, 50)  # Show 50 pages per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'session': session,
        'page_obj': page_obj,
        'pages': page_obj,
    }
    return render(request, 'crawler_app/session_all_pages.html', context)
