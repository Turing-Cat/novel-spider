import asyncio
from dataclasses import dataclass

from core.scheduler import Scheduler
from models.database import Chapter


@dataclass
class _Book:
    title: str = "Concurrency Book"
    total_chapters: int = 3


class _FakeDB:
    def __init__(self):
        self.pending = [
            Chapter(id=1, book_id="b", chapter_num=1, title="c1", url="u1"),
            Chapter(id=2, book_id="b", chapter_num=2, title="c2", url="u2"),
            Chapter(id=3, book_id="b", chapter_num=3, title="c3", url="u3"),
        ]
        self.updated = 0

    def get_book(self, book_id):
        return _Book()

    def get_pending_chapters(self, book_id, limit=100):
        items = self.pending[:limit]
        self.pending = self.pending[limit:]
        return items

    def update_chapter(self, chapter):
        self.updated += 1

    def mark_chapter_failed(self, chapter_id, retry_count):
        raise AssertionError("should not fail in this test")


class _Spider:
    def __init__(self):
        self.in_flight = 0
        self.peak = 0

    async def download_chapter(self, chapter):
        self.in_flight += 1
        self.peak = max(self.peak, self.in_flight)
        await asyncio.sleep(0.05)
        chapter.content = "ok"
        self.in_flight -= 1
        return True


async def _run():
    db = _FakeDB()
    spider = _Spider()
    scheduler = Scheduler(db=db, max_concurrent=3, delay=0)
    stats = await scheduler.download_book(book_id="b", spider=spider)
    return stats, spider, db


def test_scheduler_runs_chapters_concurrently():
    stats, spider, db = asyncio.run(_run())

    assert stats.success == 3
    assert db.updated == 3
    assert spider.peak >= 2
