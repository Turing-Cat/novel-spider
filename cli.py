# -*- coding: utf-8 -*-
"""命令行接口"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from models.database import Database, Book
from core.hybrid_fetcher import HybridContentFetcher
from core.scheduler import Scheduler
from sites.base import get_spider
from config.settings import DATABASE_PATH, MAX_CONCURRENT_REQUESTS, REQUEST_DELAY

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class NovelSpiderCLI:
    """命令行接口"""

    def __init__(self):
        self.db = Database(str(DATABASE_PATH))
        self.fetcher = None

    async def init(self):
        """初始化"""
        self.fetcher = HybridContentFetcher(db=self.db)

    async def cleanup(self):
        """清理资源"""
        if self.fetcher:
            await self.fetcher.close()

    async def add_book(self, book_id: str, site: str = "69shuba"):
        """添加书籍"""
        logger.info(f"正在添加书籍: {book_id}")

        spider = get_spider(site, self.fetcher)
        novel_info = await spider.get_novel_info(book_id)

        # 检查是否已存在
        existing = self.db.get_book(book_id)
        if existing:
            logger.info(f"书籍已存在: {existing.title}")
            return existing

        # 创建书籍记录
        book = Book(
            book_id=book_id,
            title=novel_info.title,
            author=novel_info.author,
            description=novel_info.description,
            category=novel_info.category,
            status=novel_info.status,
            source=site,
        )
        self.db.add_book(book)

        # 获取章节列表
        logger.info("正在获取章节列表...")
        chapter_list = await spider.get_chapter_list(book_id)

        # 添加章节到数据库
        from models.database import Chapter
        chapters = [
            Chapter(
                book_id=book_id,
                chapter_num=ch.chapter_num,
                title=ch.title,
                url=ch.url,
            )
            for ch in chapter_list
        ]
        count = self.db.add_chapters(book_id, chapters)

        logger.info(f"添加成功: {book.title} ({count} 章)")
        return book

    async def download_book(self, book_id: str, site: str = "69shuba", limit: int = None):
        """下载书籍（支持断点续传）"""
        book = self.db.get_book(book_id)
        if not book:
            logger.error(f"书籍不存在: {book_id}")
            return

        logger.info(f"开始下载: {book.title}")
        stats = self.db.get_book_stats(book_id)
        logger.info(f"进度: {stats['completed']}/{stats['total']} ({stats['progress']:.1f}%)")

        spider = get_spider(site, self.fetcher)
        scheduler = Scheduler(
            db=self.db,
            max_concurrent=MAX_CONCURRENT_REQUESTS,
            delay=REQUEST_DELAY,
        )

        async def on_progress(download_stats):
            if download_stats.success > 0 and download_stats.success % 10 == 0:
                progress = self.db.get_book_stats(book_id)
                logger.info(
                    f"进度: {progress['completed']}/{progress['total']} ({progress['progress']:.1f}%)"
                )

        result = await scheduler.download_book(
            book_id=book_id,
            spider=spider,
            limit=limit,
            on_progress=on_progress,
        )

        # 最终统计
        stats = self.db.get_book_stats(book_id)
        logger.info(f"下载完成: 成功 {result.success}, 失败 {result.failed}")
        logger.info(f"最终进度: {stats['completed']}/{stats['total']} ({stats['progress']:.1f}%)")

    async def export_book(self, book_id: str, output: str = None):
        """导出书籍"""
        book = self.db.get_book(book_id)
        if not book:
            logger.error(f"书籍不存在: {book_id}")
            return

        if output is None:
            output = f"{book.title}.txt"

        self.db.export_book(book_id, output)
        logger.info(f"导出成功: {output}")

    def list_books(self, source: str = None):
        """列出书籍"""
        books = self.db.list_books(source=source)

        if not books:
            logger.info("没有书籍")
            return

        print(f"\n{'书籍ID':<12} {'标题':<30} {'作者':<15} {'进度':<10}")
        print("-" * 70)

        for book in books:
            stats = self.db.get_book_stats(book.book_id)
            progress = f"{stats['completed']}/{stats['total']}"
            print(f"{book.book_id:<12} {book.title[:30]:<30} {book.author[:15]:<15} {progress:<10}")

    def show_book(self, book_id: str):
        """显示书籍详情"""
        book = self.db.get_book(book_id)
        if not book:
            logger.error(f"书籍不存在: {book_id}")
            return

        stats = self.db.get_book_stats(book_id)

        print(f"\n{'='*50}")
        print(f"书名: {book.title}")
        print(f"作者: {book.author}")
        print(f"分类: {book.category}")
        print(f"状态: {book.status}")
        print(f"来源: {book.source}")
        print(f"{'='*50}")
        print(f"总字数: {book.word_count:,}")
        print(f"总章节: {stats['total']}")
        print(f"已下载: {stats['completed']}")
        print(f"待下载: {stats['pending']}")
        print(f"进度: {stats['progress']:.1f}%")
        print(f"创建时间: {book.created_at}")


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="小说爬虫 Pro")
    subparsers = parser.add_subparsers(dest='command', help='子命令')

    # 添加书籍命令
    add_parser = subparsers.add_parser('add', help='添加书籍')
    add_parser.add_argument('book_id', help='书籍ID')
    add_parser.add_argument('--site', default='69shuba', help='网站 (默认: 69shuba)')

    # 下载书籍命令
    download_parser = subparsers.add_parser('download', help='下载书籍')
    download_parser.add_argument('book_id', help='书籍ID')
    download_parser.add_argument('--site', default='69shuba', help='网站 (默认: 69shuba)')
    download_parser.add_argument('--limit', type=int, help='下载章节数限制')

    # 导出书籍命令
    export_parser = subparsers.add_parser('export', help='导出书籍')
    export_parser.add_argument('book_id', help='书籍ID')
    export_parser.add_argument('-o', '--output', help='输出文件路径')

    # 列出书籍命令
    list_parser = subparsers.add_parser('list', help='列出书籍')
    list_parser.add_argument('--site', help='按网站筛选')

    # 显示书籍详情命令
    show_parser = subparsers.add_parser('show', help='显示书籍详情')
    show_parser.add_argument('book_id', help='书籍ID')

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    cli = NovelSpiderCLI()
    try:
        await cli.init()

        if args.command == 'add':
            await cli.add_book(args.book_id, args.site)

        elif args.command == 'download':
            await cli.download_book(args.book_id, args.site, args.limit)

        elif args.command == 'export':
            await cli.export_book(args.book_id, args.output)

        elif args.command == 'list':
            cli.list_books(args.site)

        elif args.command == 'show':
            cli.show_book(args.book_id)

    finally:
        await cli.cleanup()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("用户中断")
        sys.exit(0)
