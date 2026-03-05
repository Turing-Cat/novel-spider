# -*- coding: utf-8 -*-
"""任务调度器 - 并发控制和进度管理"""

import asyncio
from typing import Optional, Callable
from dataclasses import dataclass
from datetime import datetime
import logging

from models.database import Database, Chapter

logger = logging.getLogger(__name__)


@dataclass
class DownloadStats:
    """下载统计"""
    total: int = 0
    success: int = 0
    failed: int = 0
    skipped: int = 0
    start_time: Optional[datetime] = None

    @property
    def progress(self) -> float:
        if self.total == 0:
            return 0
        return self.success / self.total * 100

    @property
    def elapsed(self) -> float:
        if not self.start_time:
            return 0
        return (datetime.now() - self.start_time).total_seconds()


class Scheduler:
    """任务调度器"""

    def __init__(self, db: Database, max_concurrent: int = 5, delay: float = 1.0):
        self.db = db
        self.max_concurrent = max_concurrent
        self.delay = delay
        self.stats = DownloadStats()
        self._running = False
        self._paused = False

    async def download_book(
        self,
        book_id: str,
        spider,
        limit: int = None,
        on_progress: Callable = None,
        on_complete: Callable = None
    ) -> DownloadStats:
        """
        下载整本书

        Args:
            book_id: 书籍ID
            spider: 站点 spider 实例（需实现 download_chapter）
            limit: 成功下载章节数上限
            on_progress: 进度回调 (stats: DownloadStats) -> None
            on_complete: 完成回调 (stats: DownloadStats) -> None
        """
        self._running = True
        self.stats = DownloadStats(start_time=datetime.now())

        # 获取书籍信息
        book = self.db.get_book(book_id)
        if not book:
            logger.error(f"Book {book_id} not found")
            return self.stats

        self.stats.total = limit if limit else book.total_chapters

        logger.info(f"开始下载: {book.title} ({self.stats.total} 章)")

        try:
            while self._running:
                if limit and self.stats.success >= limit:
                    logger.info(f"已达到下载限制: {limit}")
                    break

                # 获取待下载章节
                batch_limit = self.max_concurrent
                if limit:
                    batch_limit = min(batch_limit, limit - self.stats.success)

                pending = self.db.get_pending_chapters(book_id, limit=batch_limit)

                if not pending:
                    break

                logger.info(f"本批次: {len(pending)} 章")

                # 并发下载
                tasks = [self._download_chapter(spider, ch) for ch in pending]
                results = await asyncio.gather(*tasks, return_exceptions=True)

                for chapter, result in zip(pending, results):
                    if isinstance(result, Exception):
                        logger.error(f"下载异常: {chapter.title} - {result}")
                        self.db.mark_chapter_failed(chapter.id, chapter.retry_count + 1)
                        self.stats.failed += 1
                        continue

                    if result:
                        self.db.update_chapter(chapter)
                        self.stats.success += 1
                    else:
                        self.db.mark_chapter_failed(chapter.id, chapter.retry_count + 1)
                        self.stats.failed += 1

                if limit and self.stats.success >= limit:
                    if on_progress:
                        await on_progress(self.stats)
                    logger.info(f"已达到下载限制: {limit}")
                    break

                # 回调
                if on_progress:
                    await on_progress(self.stats)

                # 延迟
                if self.delay > 0:
                    await asyncio.sleep(self.delay)

        finally:
            self._running = False

        if on_complete:
            await on_complete(self.stats)

        return self.stats

    async def _download_chapter(self, spider, chapter: Chapter) -> bool:
        """下载单个章节（内部方法）"""
        if self._paused:
            await asyncio.sleep(0.1)
            return False

        return await spider.download_chapter(chapter)

    def pause(self):
        """暂停下载"""
        self._paused = True

    def resume(self):
        """继续下载"""
        self._paused = False

    def stop(self):
        """停止下载"""
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_paused(self) -> bool:
        return self._paused
