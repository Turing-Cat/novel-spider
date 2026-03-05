import asyncio
from dataclasses import dataclass

from cli import NovelSpiderCLI
from models.database import Chapter


@dataclass
class _Book:
    title: str = "Test Book"
    total_chapters: int = 100


class _FakeDB:
    def __init__(self):
        self.updated = 0
        self.failed = 0
        self.pending = [
            Chapter(id=i + 1, book_id="55738", chapter_num=i + 1, title=f"ch-{i+1}", url=f"https://x/{i+1}")
            for i in range(100)
        ]

    def get_book(self, book_id):
        return _Book()

    def get_book_stats(self, book_id):
        return {"completed": self.updated, "total": 100, "progress": self.updated, "pending": 100 - self.updated}

    def get_pending_chapters(self, book_id, limit=100):
        # 模拟数据库返回 pending 切片
        current = self.pending[:limit]
        self.pending = self.pending[limit:]
        return current

    def update_chapter(self, chapter):
        self.updated += 1

    def mark_chapter_failed(self, chapter_id, retry_count):
        self.failed += 1


class _FakeSpider:
    async def download_chapter(self, chapter):
        chapter.content = "ok"
        return True


async def _run_limit_test(monkeypatch):
    cli = NovelSpiderCLI()
    cli.db = _FakeDB()
    cli.fetcher = object()

    monkeypatch.setattr("cli.get_spider", lambda site, fetcher: _FakeSpider())

    await cli.download_book("55738", site="69shuba", limit=5)
    return cli.db


def test_download_limit_stops_within_batch(monkeypatch):
    db = asyncio.run(_run_limit_test(monkeypatch))
    assert db.updated == 5
    assert db.failed == 0
