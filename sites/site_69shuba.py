# -*- coding: utf-8 -*-
"""69书吧爬虫实现

网站: https://www.69shuba.com
特点: Cloudflare 保护，章节列表页有特殊格式
"""

import re
import logging
from typing import List
from bs4 import BeautifulSoup

from core.spider import BaseSiteSpider, NovelInfo, ChapterInfo
from models.database import Chapter
from sites.base import register_spider

logger = logging.getLogger(__name__)


@register_spider('69shuba')
class Shu69Spider(BaseSiteSpider):
    """69书吧爬虫实现"""

    SITE_NAME = "69shuba"
    BASE_URL = "https://www.69shuba.com"

    # 69书吧特定的内容选择器
    CONTENT_SELECTORS = [
        '#content',
        '.txt',
        '.novel_content',
        'article',
    ]

    def __init__(self, fetcher, config=None):
        super().__init__(fetcher, config)
        self.base_url = config.get('base_url', self.BASE_URL) if config else self.BASE_URL

    async def parse_novel_info(self, book_id: str) -> NovelInfo:
        """
        解析小说信息

        页面: https://www.69shuba.com/book/{book_id}.htm
        """
        url = f"{self.base_url}/book/{book_id}.htm"

        # 使用 Jina API 获取页面内容（更可靠），跳过验证和清理链接
        html = await self.fetcher.fetch_content(
            url,
            skip_validation=True,
            clean_links=False,
            page_type="book_info",
        )

        if not html:
            # 尝试直接获取 HTML
            html = await self.fetcher.fetch_html(url)

        if not html:
            raise Exception(f"无法获取书籍信息: {url}")

        # 解析字段 - 支持 Markdown 格式
        info = NovelInfo(
            book_id=book_id,
            title=self._extract_title_from_markdown(html),
            author=self._extract_author_from_markdown(html),
            category=self._extract_category_from_markdown(html),
            description=self._extract_description_from_markdown(html),
            status=self._extract_status(html),
        )

        # 如果标题为空，尝试从 Markdown 链接中提取
        if not info.title:
            # 尝试从 Markdown 格式提取: [书名](url)
            title_match = re.search(r'\[([^\]]+)\]\(https://www\.69shuba\.com/book/' + book_id + r'\)', html)
            if title_match:
                info.title = title_match.group(1).strip()

        if not info.title:
            # 尝试从 HTML 中提取 title
            title_match = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE)
            if title_match:
                info.title = title_match.group(1).split('_')[0].split('最新章节')[0].strip()

        logger.info(f"解析书籍信息: {info.title} - {info.author}")
        return info

    async def parse_chapter_list(self, book_id: str) -> List[ChapterInfo]:
        """
        解析章节列表

        页面: https://www.69shuba.com/book/{book_id}/
        返回: Markdown 格式的章节列表
        """
        url = f"{self.base_url}/book/{book_id}/"

        # 使用 Jina API 获取（返回 Markdown 格式），跳过验证，保留链接
        html = await self.fetcher.fetch_content(
            url,
            skip_validation=True,
            clean_links=False,
            page_type="chapter_list",
        )

        if not html:
            raise Exception(f"无法获取章节列表: {url}")

        chapters = []

        # 匹配 Jina API 返回的 Markdown 链接格式:
        # * [第1144章 终章 在你我老去之前（二）](https://www.69shuba.com/txt/55738/40702784)
        pattern = r'\*\s+\[([^\]]+)\]\((https://www\.69shuba\.com/txt/\d+/[\d]+)\)'

        for match in re.finditer(pattern, html):
            title = match.group(1).strip()
            chapter_url = match.group(2)

            # 跳过非章节链接
            if not self._is_chapter_title(title):
                continue

            chapters.append(ChapterInfo(
                title=title,
                url=chapter_url,
            ))

        # 69书吧章节列表是倒序的，需要反转
        chapters.reverse()

        # 分配章节号
        for i, ch in enumerate(chapters, 1):
            ch.chapter_num = i

        logger.info(f"解析章节列表: 共 {len(chapters)} 章")
        return chapters

    async def download_chapter(self, chapter: Chapter) -> bool:
        """
        下载单个章节

        Args:
            chapter: 章节对象

        Returns:
            是否成功
        """
        try:
            # 使用三层策略获取内容，清理链接（移除导航等）
            content = await self.fetcher.fetch_content(
                chapter.url,
                custom_selector=self.CONTENT_SELECTORS[0],
                clean_links=True,  # 清理导航链接
                page_type="chapter_content",
            )

            if content and self.fetcher._validate_content(content):
                chapter.content = content
                chapter.word_count = len(content)
                chapter.status = 'completed'
                logger.debug(f"下载成功: {chapter.title}")
                return True
            else:
                chapter.status = 'failed'
                logger.warning(f"下载失败: {chapter.title}")
                return False

        except Exception as e:
            logger.error(f"下载异常: {chapter.title} - {e}")
            chapter.status = 'failed'
            return False

    def _extract_title_from_markdown(self, html: str) -> str:
        """从 Markdown 格式中提取标题"""
        # Jina API 返回的格式: Title: 书名
        title_match = re.search(r'^Title:\s*(.+?)$', html, re.MULTILINE)
        if title_match:
            title = title_match.group(1).strip()
            # 清理后缀
            title = re.sub(r'\s*[-_|].*$', '', title)  # 移除 - 后面的内容
            return title
        return ""

    def _extract_author_from_markdown(self, html: str) -> str:
        """从 Markdown 格式中提取作者"""
        # 匹配: 作者：[作者名](url)
        match = re.search(r'作者[：:]\s*\[([^\]]+)\]', html)
        if match:
            return match.group(1).strip()
        # 匹配: 作者：作者名
        match = re.search(r'作者[：:]\s*([^\n\[]+)', html)
        if match:
            return match.group(1).strip()
        return ""

    def _extract_category_from_markdown(self, html: str) -> str:
        """从 Markdown 格式中提取分类"""
        # 匹配: 分类：[分类名](url)
        match = re.search(r'分类[：:]\s*\[([^\]]+)\]', html)
        if match:
            return match.group(1).strip()
        return ""

    def _extract_field_from_markdown(self, html: str, patterns: List[str], before: bool = False) -> str:
        """从 Markdown 格式中提取字段"""
        for pattern in patterns:
            if before:
                # 在匹配行之前查找标题
                lines = html.split('\n')
                for i, line in enumerate(lines):
                    if pattern in line:
                        # 在前面几行查找标题链接
                        for j in range(max(0, i-5), i):
                            title_match = re.search(r'\[([^\]]+)\]\(', lines[j])
                            if title_match:
                                return title_match.group(1).strip()
                break

            # 尝试多种模式
            regex_patterns = [
                rf'{pattern}\s*[:：]\s*([^\n<]+)',
                rf'{pattern}\s*[：:]\s*<[^>]*>([^<]+)',
                rf'<[^>]*{pattern}[^>]*>([^<]+)',
            ]

            for regex in regex_patterns:
                match = re.search(regex, html, re.IGNORECASE)
                if match:
                    return match.group(1).strip()

        return ""

    def _extract_description_from_markdown(self, html: str) -> str:
        """从 Markdown 格式中提取简介"""
        # 尝试提取简介部分
        patterns = [
            r'简介[：:]\s*([^\n]+(?:\n[^<\*]+)*)',
            r'描述[：:]\s*([^\n]+(?:\n[^<\*]+)*)',
        ]

        for pattern in patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                desc = match.group(1).strip()
                # 清理 Markdown 标记
                desc = re.sub(r'[#\*\[\]]', '', desc)
                return desc[:500]  # 限制长度

        return ""

    def _extract_field(self, html: str, patterns: List[str]) -> str:
        """从 HTML 中提取字段"""
        for pattern in patterns:
            # 尝试多种模式
            regex_patterns = [
                rf'{pattern}\s*[:：]\s*([^\n<]+)',
                rf'{pattern}\s*[：:]\s*<[^>]*>([^<]+)',
                rf'<[^>]*{pattern}[^>]*>([^<]+)',
            ]

            for regex in regex_patterns:
                match = re.search(regex, html, re.IGNORECASE)
                if match:
                    return match.group(1).strip()

        return ""

    def _extract_description(self, html: str) -> str:
        """提取简介"""
        # 尝试提取简介部分
        patterns = [
            r'简介[：:]\s*([^\n]+(?:\n[^<]+)*)',
            r'描述[：:]\s*([^\n]+(?:\n[^<]+)*)',
            r'<div[^>]*intro[^>]*>(.*?)</div>',
        ]

        for pattern in patterns:
            match = re.search(pattern, html, re.IGNORECASE | re.DOTALL)
            if match:
                desc = match.group(1).strip()
                # 清理 HTML 标签
                desc = re.sub(r'<[^>]+>', '', desc)
                return desc[:500]  # 限制长度

        return ""

    def _extract_status(self, html: str) -> str:
        """提取状态"""
        if '连载' in html or '更新中' in html:
            return 'ongoing'
        elif '完结' in html or '完成' in html:
            return 'completed'
        return 'unknown'

    def _is_chapter_title(self, title: str) -> bool:
        """判断是否是章节标题"""
        # 章节标题通常包含这些关键词
        chapter_patterns = [
            r'^第[\d\w零一二三四五六七八九十百千万]+[章回节卷篇]',  # 第X章/回/节/卷/篇
            r'^序[章节言]',  # 序章/序言
            r'^楔子',  # 楔子
            r'^卷[一二三四五六七八九十\d]+',  # 卷X
            r'^[\d\s]+章',  # 1234章 格式
        ]

        for pattern in chapter_patterns:
            if re.match(pattern, title):
                return True

        return False
