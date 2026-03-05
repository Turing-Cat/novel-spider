# -*- coding: utf-8 -*-
"""爬虫基类"""

from abc import ABC, abstractmethod
from typing import List, Dict, Optional
from dataclasses import dataclass

from models.database import Book, Chapter
from core.fetcher import ContentFetcher


@dataclass
class NovelInfo:
    """小说信息"""
    book_id: str
    title: str
    author: str = ""
    description: str = ""
    category: str = ""
    cover_url: str = ""
    status: str = "unknown"
    total_chapters: int = 0


@dataclass
class ChapterInfo:
    """章节信息"""
    title: str
    url: str
    chapter_num: int = 0


class BaseSiteSpider(ABC):
    """网站爬虫基类"""

    # 子类需要定义这些属性
    SITE_NAME: str = ""
    BASE_URL: str = ""

    def __init__(self, fetcher: ContentFetcher, config: Dict = None):
        self.fetcher = fetcher
        self.config = config or {}

    @abstractmethod
    async def parse_novel_info(self, book_id: str) -> NovelInfo:
        """
        解析小说信息

        Args:
            book_id: 书籍ID

        Returns:
            NovelInfo 对象
        """
        pass

    @abstractmethod
    async def parse_chapter_list(self, book_id: str) -> List[ChapterInfo]:
        """
        解析章节列表

        Args:
            book_id: 书籍ID

        Returns:
            章节信息列表
        """
        pass

    @abstractmethod
    async def download_chapter(self, chapter: Chapter) -> bool:
        """
        下载单个章节

        Args:
            chapter: 章节对象

        Returns:
            是否成功
        """
        pass

    async def get_novel_info(self, book_id: str) -> NovelInfo:
        """获取小说信息（带缓存）"""
        return await self.parse_novel_info(book_id)

    async def get_chapter_list(self, book_id: str) -> List[ChapterInfo]:
        """获取章节列表（带缓存）"""
        return await self.parse_chapter_list(book_id)
