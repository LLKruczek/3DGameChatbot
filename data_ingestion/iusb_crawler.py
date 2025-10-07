#!/usr/bin/env python3
"""
Web Crawler for Indiana University South Bend Computer Science Website
Crawls https://www.cs.iusb.edu/ and saves webpages to local storage
"""

import os
import time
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

class IUSBCrawler:
    def __init__(self, base_url: str = "https://www.cs.iusb.edu/", 
                 output_dir: str = "crawled_pages",
                 max_pages: int = 100,
                 delay: float = 1.0):
        """
        Initialize the web crawler
        
        Args:
            base_url: The base URL to start crawling from
            output_dir: Directory to save crawled pages
            max_pages: Maximum number of pages to crawl
            delay: Delay between requests in seconds
        """
        self.base_url = base_url
        self.domain = urllib.parse.urlparse(base_url).netloc
        self.output_dir = Path(output_dir)
        self.max_pages = max_pages
        self.delay = delay
        
        # Track visited URLs and discovered links
        self.visited_urls: Set[str] = set()
        self.discovered_links: Set[str] = set()
        self.crawl_data: Dict[str, Dict] = {}
        
        # Setup logging
        self._setup_logging()
        
        # Create output directory
        self.output_dir.mkdir(exist_ok=True)
        
        # Setup robots.txt parser
        self.robot_parser = urllib.robotparser.RobotFileParser()
        self._setup_robots_txt()
    
    def _setup_logging(self):
        """Setup logging configuration"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('crawler.log'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def _setup_robots_txt(self):
        """Setup robots.txt parser"""
        try:
            robots_url = urllib.parse.urljoin(self.base_url, '/robots.txt')
            self.robot_parser.set_url(robots_url)
            self.robot_parser.read()
            self.logger.info("Robots.txt loaded successfully")
        except Exception as e:
            self.logger.warning(f"Could not load robots.txt: {e}")
    
    def _can_fetch(self, url: str) -> bool:
        """Check if we can fetch the URL according to robots.txt"""
        try:
            return self.robot_parser.can_fetch("*", url)
        except:
            return True  # Default to allowing if robots.txt fails
    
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
    
    def _save_page(self, url: str, content: str, soup: BeautifulSoup) -> str:
        """Save the page content to file"""
        filename = self._get_safe_filename(url)
        filepath = self.output_dir / filename
        
        # Create subdirectories if needed
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        # Save HTML content
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        
        # Save metadata
        metadata = {
            'url': url,
            'title': soup.title.string if soup.title else '',
            'links': self._extract_links(soup, url),
            'crawled_at': time.strftime('%Y-%m-%d %H:%M:%S'),
            'file_path': str(filepath)
        }
        
        metadata_file = filepath.with_suffix('.json')
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2)
        
        return str(filepath)
    
    def _fetch_page(self, url: str) -> Optional[tuple]:
        """Fetch a single page"""
        if not self._can_fetch(url):
            self.logger.warning(f"Robots.txt disallows fetching: {url}")
            return None
        
        try:
            # Create request with headers
            headers = {
                'User-Agent': 'IUSBCrawler/1.0 (Educational Web Crawler)',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'Connection': 'keep-alive',
            }
            
            req = Request(url, headers=headers)
            
            with urlopen(req, timeout=30) as response:
                content = response.read().decode('utf-8', errors='ignore')
                soup = BeautifulSoup(content, 'html.parser')
                
                return content, soup
                
        except HTTPError as e:
            self.logger.error(f"HTTP Error {e.code} for {url}: {e.reason}")
            return None
        except URLError as e:
            self.logger.error(f"URL Error for {url}: {e.reason}")
            return None
        except Exception as e:
            self.logger.error(f"Error fetching {url}: {e}")
            return None
    
    def crawl(self):
        """Main crawling method"""
        self.logger.info(f"Starting crawl of {self.base_url}")
        self.logger.info(f"Output directory: {self.output_dir}")
        self.logger.info(f"Max pages: {self.max_pages}")
        
        # Start with the base URL
        urls_to_visit = [self.base_url]
        
        while urls_to_visit and len(self.visited_urls) < self.max_pages:
            url = urls_to_visit.pop(0)
            
            if url in self.visited_urls:
                continue
            
            self.logger.info(f"Crawling {url} ({len(self.visited_urls) + 1}/{self.max_pages})")
            
            # Fetch the page
            result = self._fetch_page(url)
            if result is None:
                continue
            
            content, soup = result
            
            # Save the page
            filepath = self._save_page(url, content, soup)
            self.logger.info(f"Saved to: {filepath}")
            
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
        
        self._save_crawl_summary()
        self.logger.info(f"Crawl completed. Visited {len(self.visited_urls)} pages.")
    
    def _save_crawl_summary(self):
        """Save a summary of the crawl"""
        summary = {
            'crawl_info': {
                'base_url': self.base_url,
                'max_pages': self.max_pages,
                'delay': self.delay,
                'crawl_date': time.strftime('%Y-%m-%d %H:%M:%S'),
                'total_pages_crawled': len(self.visited_urls),
                'total_links_discovered': len(self.discovered_links)
            },
            'visited_urls': list(self.visited_urls),
            'discovered_links': list(self.discovered_links)
        }
        
        summary_file = self.output_dir / 'crawl_summary.json'
        with open(summary_file, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2)
        
        self.logger.info(f"Crawl summary saved to: {summary_file}")


def main():
    """Main function to run the crawler"""
    # Create crawler instance
    crawler = IUSBCrawler(
        base_url="https://www.cs.iusb.edu/",
        output_dir="crawled_pages",
        max_pages=50,  # Limit to 50 pages to be respectful
        delay=2.0      # 2 second delay between requests
    )
    
    # Start crawling
    crawler.crawl()


if __name__ == "__main__":
    main() 