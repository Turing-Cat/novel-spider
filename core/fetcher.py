# -*- coding: utf-8 -*-
"""内容获取器 - 三层解析策略

策略顺序:
1. 定制规则解析 (CSS选择器) - 最快
2. Trafilatura 智能解析 - 智能
3. Jina API 兜底 - 最可靠
"""

import asyncio
import aiohttp
import re
import random
import logging
from typing import Optional, List, Dict
from bs4 import BeautifulSoup
from urllib.parse import urljoin

try:
    import trafilatura
    TRAFILATURA_AVAILABLE = True
except ImportError:
    TRAFILATURA_AVAILABLE = False
    print("Warning: Trafilatura not available, falling back to other methods")

from config.settings import JINA_API_URL, UA_POOL, REQUEST_TIMEOUT

logger = logging.getLogger(__name__)


class ContentFetcher:
    """内容获取器 - 三层解析策略"""

    NOISE_PATTERNS = [
        r'本章完',
        r'感谢.*打赏',
        r'天才一秒',
        r'推荐票',
        r'广告',
        r'loading',
        r'503 Service Unavailable',
        r'Just a moment',
        r'cf_chl_opt',
        r'请.*浏览器',
        r'访问.*频繁',
    ]

    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.ua_pool = self.config.get('ua_pool', UA_POOL)
        self.timeout = self.config.get('timeout', REQUEST_TIMEOUT)
        self.jina_api = JINA_API_URL
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """获取或创建 HTTP session"""
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            connector = aiohttp.TCPConnector(limit=10, limit_per_host=5)
            self._session = aiohttp.ClientSession(
                timeout=timeout,
                connector=connector
            )
        return self._session

    async def close(self):
        """关闭 session"""
        if self._session and not self._session.closed:
            await self._session.close()

    async def fetch_content(
        self,
        url: str,
        custom_selector: str = None,
        skip_validation: bool = False,
        clean_links: bool = False,
        page_type: str = None,
    ) -> Optional[str]:
        """
        按顺序尝试三种策略获取内容

        Args:
            url: 目标 URL
            custom_selector: 自定义 CSS 选择器
            skip_validation: 跳过内容验证（用于列表页等）
            clean_links: 清理 Markdown 链接（用于内容页）
            page_type: 页面类型（兼容参数，当前实现未使用）

        Returns:
            提取的文本内容，失败返回 None
        """
        # 策略1: 定制规则解析
        content = await self._fetch_with_custom_rules(url, custom_selector)
        if content and (self._validate_content(content) or skip_validation):
            return content

        # 策略2: Trafilatura 智能解析
        if TRAFILATURA_AVAILABLE:
            content = await self._fetch_with_trafilatura(url)
            if content and (self._validate_content(content) or skip_validation):
                return content

        # 策略3: Jina API 兜底
        content = await self._fetch_with_jina(url, clean_links=clean_links)
        if content and (self._validate_content(content) or skip_validation):
            return content

        return None

    async def _fetch_with_custom_rules(self, url: str, selector: str = None) -> Optional[str]:
        """策略1: 定制规则解析 (CSS选择器)"""
        session = await self._get_session()
        try:
            headers = {"User-Agent": random.choice(self.ua_pool)}
            async with session.get(url, headers=headers) as resp:
                if resp.status != 200:
                    return None

                html = await resp.text(encoding='utf-8', errors='ignore')

                # 检查是否被Cloudflare拦截
                if self._is_blocked(html):
                    return None

                soup = BeautifulSoup(html, 'lxml')

                # 使用自定义选择器或默认规则
                if selector:
                    content_div = soup.select_one(selector)
                else:
                    # 尝试常见的内容选择器
                    content_div = (
                        soup.select_one('#content') or
                        soup.select_one('.content') or
                        soup.select_one('.article-content') or
                        soup.select_one('.txt') or
                        soup.select_one('article')
                    )

                if content_div:
                    text = content_div.get_text(separator='\n')
                    return self._clean_content(text)

                return None

        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            return None
        except Exception:
            return None

    async def _fetch_with_trafilatura(self, url: str) -> Optional[str]:
        """策略2: Trafilatura 智能解析"""
        if not TRAFILATURA_AVAILABLE:
            return None

        try:
            # Trafilatura 是同步的，在线程池中运行
            loop = asyncio.get_event_loop()
            downloaded = await loop.run_in_executor(
                None,
                lambda: trafilatura.fetch_url(url)
            )

            if downloaded:
                content = await loop.run_in_executor(
                    None,
                    lambda: trafilatura.extract(
                        downloaded,
                        include_comments=False,
                        include_tables=False,
                        no_fallback=False
                    )
                )
                if content and len(content) > 100:
                    return self._clean_content(content)

            return None

        except Exception:
            return None

    async def _fetch_with_jina(self, url: str, clean_links: bool = False) -> Optional[str]:
        """策略3: Jina API 兜底"""
        session = await self._get_session()
        try:
            jina_url = self.jina_api.format(url)
            # Jina API 不需要自定义 User-Agent，使用默认的即可
            async with session.get(jina_url, timeout=aiohttp.ClientTimeout(total=60)) as resp:
                if resp.status == 200:
                    text = await resp.text(encoding='utf-8', errors='ignore')
                    # Jina 返回的是 Markdown 格式的纯文本
                    if clean_links:
                        return self._clean_jina_output(text)
                    else:
                        # 对于列表页，保留 Markdown 格式
                        return self._clean_basic(text)

            return None

        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            logger.warning(f"Jina API request failed: {e}")
            return None
        except Exception as e:
            logger.error(f"Jina API unexpected error: {e}")
            return None

    def _clean_basic(self, text: str) -> str:
        """基础清理 - 只移除多余空行"""
        # 移除多余的空行
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()

    def _validate_content(self, content: Optional[str]) -> bool:
        """验证内容有效性"""
        if not content:
            return False

        content = content.strip()

        # 长度检查
        if len(content) < 50:
            return False

        # 检查噪音内容
        for pattern in self.NOISE_PATTERNS:
            if re.search(pattern, content, re.IGNORECASE):
                # 如果整个内容都是噪音，返回 False
                if len(re.findall(pattern, content, re.IGNORECASE)) > 3:
                    return False

        # 检查是否包含足够的中文
        chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', content))
        if chinese_chars < 20:
            return False

        return True

    def _clean_content(self, text: str) -> str:
        """清理内容"""
        lines = text.split('\n')
        cleaned = []

        for line in lines:
            line = line.strip()
            if line and not self._is_noise_line(line):
                cleaned.append(line)

        return '\n\n'.join(cleaned)

    def _clean_jina_output(self, text: str) -> str:
        """清理 Jina API 输出"""
        # 移除 Jina 添加的链接
        text = re.sub(r'\[.*?\]\(.*?\)', '', text)

        # 移除多余的空行
        text = re.sub(r'\n{3,}', '\n\n', text)

        return self._clean_content(text)

    def _is_noise_line(self, line: str) -> bool:
        """检测是否为噪音行"""
        for pattern in self.NOISE_PATTERNS:
            if re.search(pattern, line, re.IGNORECASE):
                return True
        return False

    def _is_blocked(self, html: str) -> bool:
        """检测是否被反爬拦截"""
        blocked_indicators = [
            'Just a moment',
            'cf_chl_opt',
            'Cloudflare',
            'challenge-platform',
            'Access denied',
            '503 Service Unavailable',
        ]
        html_lower = html.lower()
        return any(indicator.lower() in html_lower for indicator in blocked_indicators)

    async def fetch_html(self, url: str) -> Optional[str]:
        """获取原始 HTML（用于解析列表页等）"""
        session = await self._get_session()
        try:
            headers = {"User-Agent": random.choice(self.ua_pool)}
            async with session.get(url, headers=headers) as resp:
                if resp.status == 200:
                    return await resp.text(encoding='utf-8', errors='ignore')
            return None
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return None
