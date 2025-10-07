"""
Django-integrated web crawler based on the original iusb_crawler.py
"""
import os
import time
import shutil
import urllib.parse
import urllib.robotparser
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError
from bs4 import BeautifulSoup
import re
import hashlib
from pathlib import Path
import logging
from typing import Set, List, Dict, Optional
import json
from django.conf import settings
from django.utils import timezone
from .models import CrawlSession, CrawledPage


class DjangoIUSBCrawler:
    def __init__(self, session_id: int):
        """
        Initialize the Django-integrated web crawler
        
        Args:
            session_id: ID of the CrawlSession to associate with this crawl
        """
        self.session = CrawlSession.objects.get(id=session_id)
        self.base_url = self.session.base_url
        self.domain = urllib.parse.urlparse(self.base_url).netloc
        self.max_pages = self.session.max_pages
        self.delay = self.session.delay
        
        # Track visited URLs and discovered links
        self.visited_urls: Set[str] = set()
        self.discovered_links: Set[str] = set()
        
        # Setup logging
        self._setup_logging()
        
        # Create output directory
        self.output_dir = Path(settings.MEDIA_ROOT) / 'crawled_pages' / f'session_{session_id}'
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Setup robots.txt parser
        self.robot_parser = urllib.robotparser.RobotFileParser()
        self._setup_robots_txt()
    
    def _clear_previous_session_data(self):
        """Clear all previous session data to ensure fresh crawl"""
        try:
            # Delete all existing pages for this session
            deleted_pages = self.session.pages.all().delete()
            self._log_to_file('INFO', f"Cleared {deleted_pages[0]} previous pages for session {self.session.id}")
            
            # Reset session counters
            self.session.pages_crawled = 0
            self.session.total_links_discovered = 0
            self.session.save()
            
            # Clear the output directory if it exists
            if self.output_dir.exists():
                shutil.rmtree(self.output_dir)
                self._log_to_file('INFO', f"Cleared output directory: {self.output_dir}")
            
            # Recreate the output directory
            self.output_dir.mkdir(parents=True, exist_ok=True)
            
            self._log_to_file('INFO', f"Previous session data cleared successfully")
            
        except Exception as e:
            self._log_to_file('ERROR', f"Error clearing previous session data: {e}")
            raise
    
    def _setup_logging(self):
        """Setup logging configuration"""
        self.logger = logging.getLogger(f'crawler_session_{self.session.id}')
        self.logger.setLevel(logging.INFO)
        
        # Create handler if it doesn't exist
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
    
    def _log_to_file(self, level: str, message: str):
        """Log message to session log file"""
        try:
            # Create logs directory if it doesn't exist
            logs_dir = os.path.join(settings.BASE_DIR, 'logs')
            os.makedirs(logs_dir, exist_ok=True)
            
            # Create session-specific log file
            log_file = os.path.join(logs_dir, f'session_{self.session.id}.log')
            
            # Format log entry with timestamp
            from datetime import datetime
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            log_entry = f"[{timestamp}] {level}: {message}\n"
            
            # Append to log file
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(log_entry)
                
            # Also log to console
            self.logger.info(f"[{level}] {message}")
                
        except Exception as e:
            print(f"Failed to log to file: {e}")
            self.logger.error(f"Failed to log to file: {e}")
    
    def _setup_robots_txt(self):
        """Setup robots.txt parser"""
        try:
            robots_url = urllib.parse.urljoin(self.base_url, '/robots.txt')
            self.robot_parser.set_url(robots_url)
            self.robot_parser.read()
            self._log_to_file('INFO', "Robots.txt loaded successfully")
        except Exception as e:
            self._log_to_file('WARNING', f"Could not load robots.txt: {e}")
    
    def _can_fetch(self, url: str) -> bool:
        """Check if we can fetch the URL according to robots.txt"""
        try:
            return self.robot_parser.can_fetch("*", url)
        except:
            return True  # Default to allowing if robots.txt fails
    
    def _is_html_url(self, url: str) -> bool:
        """Check if URL is likely to be HTML content"""
        # Check file extension
        parsed = urllib.parse.urlparse(url)
        path = parsed.path.lower()
        
        # Common non-HTML extensions to skip
        non_html_extensions = {
            '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
            '.zip', '.rar', '.tar', '.gz', '.jpg', '.jpeg', '.png', '.gif',
            '.bmp', '.svg', '.ico', '.css', '.js', '.json', '.xml',
            '.mp3', '.mp4', '.avi', '.mov', '.wmv', '.flv', '.mkv',
            '.txt', '.rtf', '.odt', '.ods', '.odp'
        }
        
        for ext in non_html_extensions:
            if path.endswith(ext):
                return False
        
        return True
    
    def _get_safe_filename(self, url: str) -> str:
        """Convert URL to a safe filename"""
        # Remove protocol and domain
        parsed = urllib.parse.urlparse(url)
        path = parsed.path
        
        # Handle root URL
        if path == "" or path == "/":
            path = "/index"
        
        # Remove leading slash and replace internal slashes
        path = path.lstrip('/')
        path = path.replace('/', '_')
        
        # Add query parameters if they exist
        if parsed.query:
            query_hash = hashlib.md5(parsed.query.encode()).hexdigest()[:8]
            path += f"_q_{query_hash}"
        
        # Add file extension if not present
        if not path.endswith(('.html', '.htm', '.php', '.asp')):
            path += '.html'
        
        return path
    
    def _extract_links(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """Extract all links from the page"""
        links = []
        
        for link in soup.find_all('a', href=True):
            href = link['href']
            
            # Convert relative URLs to absolute
            absolute_url = urllib.parse.urljoin(base_url, href)
            
            # Only include links from the same domain
            if urllib.parse.urlparse(absolute_url).netloc == self.domain:
                links.append(absolute_url)
        
        return links
    
    def _save_page_to_database(self, url: str, content: str, soup: BeautifulSoup) -> CrawledPage:
        """Save the page content to database"""
        # Extract metadata
        links = self._extract_links(soup, url)
        title = soup.title.string if soup.title else ''
        
        # Create metadata dictionary
        metadata = {
            'links': links,
            'crawled_at': timezone.now().isoformat(),
            'file_path': str(self.output_dir / self._get_safe_filename(url))
        }
        
        # Save to database (since we cleared previous data, we can use create)
        page = CrawledPage.objects.create(
            session=self.session,
            url=url,
            title=title,
            html_content=content,
            metadata=metadata,
            file_path=str(self.output_dir / self._get_safe_filename(url))
        )
        
        # Also save to file for backup
        filepath = self.output_dir / self._get_safe_filename(url)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        
        # Save metadata file
        metadata_file = filepath.with_suffix('.json')
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2)
        
        return page
    
    def _fetch_page(self, url: str) -> Optional[tuple]:
        """Fetch a single page"""
        if not self._can_fetch(url):
            self._log_to_file('WARNING', f"Robots.txt disallows fetching: {url}")
            return None
        
        # Skip non-HTML URLs
        if not self._is_html_url(url):
            self._log_to_file('INFO', f"Skipping non-HTML file: {url}")
            return None
        
        try:
            # Create request with headers
            headers = {
                'User-Agent': 'DjangoIUSBCrawler/1.0 (Educational Web Crawler)',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'Connection': 'keep-alive',
            }
            
            req = Request(url, headers=headers)
            
            with urlopen(req, timeout=30) as response:
                # Check content type
                content_type = response.headers.get('Content-Type', '').lower()
                if not any(html_type in content_type for html_type in ['text/html', 'application/xhtml']):
                    self._log_to_file('INFO', f"Skipping non-HTML content type: {content_type} for {url}")
                    return None
                
                content = response.read().decode('utf-8', errors='ignore')
                soup = BeautifulSoup(content, 'html.parser')
                
                return content, soup
                
        except HTTPError as e:
            self._log_to_file('ERROR', f"HTTP Error {e.code} for {url}: {e.reason}")
            return None
        except URLError as e:
            self._log_to_file('ERROR', f"URL Error for {url}: {e.reason}")
            return None
        except Exception as e:
            self._log_to_file('ERROR', f"Error fetching {url}: {e}")
            return None
    
    def crawl(self):
        """Main crawling method"""
        try:
            # Clear previous session data before starting new crawl
            self._clear_previous_session_data()
            
            self.session.start_crawl()
            self._log_to_file('INFO', f"Starting crawl of {self.base_url}")
            self._log_to_file('INFO', f"Output directory: {self.output_dir}")
            self._log_to_file('INFO', f"Max pages: {self.max_pages}")
            
            # Start with the base URL
            urls_to_visit = [self.base_url]
            
            while urls_to_visit and len(self.visited_urls) < self.max_pages:
                url = urls_to_visit.pop(0)
                
                if url in self.visited_urls:
                    continue
                
                self._log_to_file('INFO', f"Crawling {url} ({len(self.visited_urls) + 1}/{self.max_pages})")
                
                # Fetch the page
                result = self._fetch_page(url)
                if result is None:
                    continue
                
                content, soup = result
                
                # Save the page
                page = self._save_page_to_database(url, content, soup)
                self._log_to_file('INFO', f"Saved page: {page.title or url}")
                
                # Mark as visited
                self.visited_urls.add(url)
                
                # Extract new links
                new_links = self._extract_links(soup, url)
                for link in new_links:
                    if link not in self.visited_urls and link not in urls_to_visit:
                        urls_to_visit.append(link)
                        self.discovered_links.add(link)
                
                
                # Respect rate limiting
                time.sleep(self.delay)
            
            # Complete the crawl
            self.session.complete_crawl(
                pages_crawled=len(self.visited_urls),
                total_links=len(self.discovered_links)
            )
            self._log_to_file('INFO', f"Crawl completed. Visited {len(self.visited_urls)} pages.")
            
        except Exception as e:
            self.session.fail_crawl(str(e))
            self._log_to_file('ERROR', f"Crawl failed: {e}")
            raise
