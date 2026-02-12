"""
Management command to run a single spider crawl.
Called by SpiderRunner as a subprocess to get a fresh reactor each time.

Usage:
    python manage.py run_spider <crawl_session_id>
"""

from django.conf import settings
from django.core.management.base import BaseCommand
from scrapy.crawler import CrawlerProcess
from crawl.spider import WebCrawlerSpider, SPIDERSETTINGS
from crawl.models import CrawlSession
import json


class Command(BaseCommand):
    help = 'Run spider for a crawl session'

    def add_arguments(self, parser):
        parser.add_argument('crawl_session_id', type=str)

    def handle(self, *args, **options):
        session_id = options['crawl_session_id']
        session = CrawlSession.objects.get(id=session_id)

        process = CrawlerProcess(SPIDERSETTINGS)
        crawler = process.create_crawler(WebCrawlerSpider)

        process.crawl(
            crawler,
            crawl_session_id=session_id,
            crawl_session=session
        )

        process.start()

        # Serialize and print stats for parent process to read
        stats = {}
        for key, value in crawler.stats.get_stats().items():
            try:
                json.dumps(value)
                stats[key] = value
            except (TypeError, ValueError):
                stats[key] = str(value)

        self.stdout.write('STATS_JSON:' + json.dumps(stats))