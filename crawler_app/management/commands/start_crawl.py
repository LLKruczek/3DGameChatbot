"""
Django management command to start a crawl session
"""
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from crawler_app.models import CrawlSession
from crawler_app.crawler import DjangoIUSBCrawler


class Command(BaseCommand):
    help = 'Start a crawl session'

    def add_arguments(self, parser):
        parser.add_argument(
            '--session-id',
            type=int,
            help='ID of the crawl session to start',
        )
        parser.add_argument(
            '--name',
            type=str,
            help='Name for a new crawl session',
        )
        parser.add_argument(
            '--url',
            type=str,
            default='https://www.cs.iusb.edu/',
            help='Base URL to crawl (default: https://www.cs.iusb.edu/)',
        )
        parser.add_argument(
            '--max-pages',
            type=int,
            default=50,
            help='Maximum number of pages to crawl (default: 50)',
        )
        parser.add_argument(
            '--delay',
            type=float,
            default=2.0,
            help='Delay between requests in seconds (default: 2.0)',
        )

    def handle(self, *args, **options):
        session_id = options.get('session_id')
        name = options.get('name')
        url = options.get('url')
        max_pages = options.get('max_pages')
        delay = options.get('delay')

        if session_id:
            # Use existing session
            try:
                session = CrawlSession.objects.get(id=session_id)
                self.stdout.write(f"Using existing session: {session.name}")
            except CrawlSession.DoesNotExist:
                raise CommandError(f"CrawlSession with id {session_id} does not exist")
        else:
            # Create new session
            if not name:
                name = f"Crawl {url} - {timezone.now().strftime('%Y-%m-%d %H:%M')}"
            
            session = CrawlSession.objects.create(
                name=name,
                base_url=url,
                max_pages=max_pages,
                delay=delay
            )
            self.stdout.write(f"Created new session: {session.name}")

        # Start the crawl
        try:
            crawler = DjangoIUSBCrawler(session.id)
            crawler.crawl()
            self.stdout.write(
                self.style.SUCCESS(f'Successfully completed crawl session: {session.name}')
            )
        except Exception as e:
            raise CommandError(f'Error during crawl: {e}')
