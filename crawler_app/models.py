from django.db import models
from django.utils import timezone
import json


class CrawlSession(models.Model):
    """Represents a crawling session"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    name = models.CharField(max_length=200, help_text="Name for this crawl session")
    base_url = models.URLField(help_text="Starting URL for the crawl")
    max_pages = models.PositiveIntegerField(default=50, help_text="Maximum pages to crawl")
    delay = models.FloatField(default=2.0, help_text="Delay between requests in seconds")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    pages_crawled = models.PositiveIntegerField(default=0)
    total_links_discovered = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} - {self.status}"
    
    def start_crawl(self):
        """Mark crawl as started"""
        self.status = 'running'
        self.started_at = timezone.now()
        self.save()
    
    def complete_crawl(self, pages_crawled, total_links):
        """Mark crawl as completed"""
        self.status = 'completed'
        self.completed_at = timezone.now()
        self.pages_crawled = pages_crawled
        self.total_links_discovered = total_links
        self.save()
    
    def fail_crawl(self, error_message):
        """Mark crawl as failed"""
        self.status = 'failed'
        self.completed_at = timezone.now()
        self.error_message = error_message
        self.save()


class CrawledPage(models.Model):
    """Represents a single crawled page"""
    session = models.ForeignKey(CrawlSession, on_delete=models.CASCADE, related_name='pages')
    url = models.URLField(max_length=2000)
    title = models.CharField(max_length=500, blank=True)
    file_path = models.CharField(max_length=500, help_text="Path to the saved HTML file")
    html_content = models.TextField(help_text="Raw HTML content")
    metadata = models.JSONField(default=dict, help_text="Page metadata (links, etc.)")
    crawled_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-crawled_at']
        unique_together = ['session', 'url']
    
    def __str__(self):
        return f"{self.title or self.url} - {self.session.name}"
    
    def get_links(self):
        """Get list of links found on this page"""
        return self.metadata.get('links', [])
    
    def get_file_size(self):
        """Get the size of the HTML content"""
        return len(self.html_content.encode('utf-8'))


class CrawlLog(models.Model):
    """Log entries for crawl sessions"""
    LEVEL_CHOICES = [
        ('INFO', 'Info'),
        ('WARNING', 'Warning'),
        ('ERROR', 'Error'),
        ('DEBUG', 'Debug'),
    ]
    
    session = models.ForeignKey(CrawlSession, on_delete=models.CASCADE, related_name='logs')
    level = models.CharField(max_length=10, choices=LEVEL_CHOICES)
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-timestamp']
    
    def __str__(self):
        return f"{self.level} - {self.message[:50]}..."
