"""
Celery tasks for the crawler app
"""
from celery import shared_task
from .models import CrawlSession
from .crawler import DjangoIUSBCrawler
import logging

logger = logging.getLogger(__name__)


@shared_task
def start_crawl_task(session_id):
    """
    Celery task to start a crawl session
    """
    try:
        session = CrawlSession.objects.get(id=session_id)
        crawler = DjangoIUSBCrawler(session_id)
        crawler.crawl()
        return f"Crawl session {session_id} completed successfully"
    except CrawlSession.DoesNotExist:
        logger.error(f"CrawlSession with id {session_id} does not exist")
        return f"CrawlSession with id {session_id} does not exist"
    except Exception as e:
        logger.error(f"Error in crawl task for session {session_id}: {e}")
        return f"Error in crawl task: {e}"
