# -*- coding: utf-8 -*-
"""混合内容获取器

目标：在保持现有接口兼容的前提下，按页面类型路由获取策略。
"""

import asyncio
import json
import logging
import random
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple
from urllib.parse import urlparse

import aiohttp
from bs4 import BeautifulSoup

from config.settings import (
    CF_DEGRADE_THRESHOLD,
    CF_RECOVERY_PROBE_SIZE,
    CF_RECOVERY_SUCCESS_RATE,
    FORCE_JINA,
    SITES_CONFIG,
)
from core.fetcher import ContentFetcher, TRAFILATURA_AVAILABLE
from core.cookie_manager import CookieManager
from core.playwright_client import PlaywrightClient

logger = logging.getLogger(__name__)


class HybridContentFetcher(ContentFetcher):
    """混合抓取器：目录/信息优先 Jina，正文优先直连+cookie。"""

    def __init__(self, db=None, config: Dict = None):
        super().__init__(config=config)
        self.db = db
        self.config = config or {}
        self.force_jina = self.config.get("force_jina", FORCE_JINA)
        self.sites_config = self.config.get("sites_config", SITES_CONFIG)

        self.cookie_manager = CookieManager(db) if db else None
        self.playwright_client = PlaywrightClient(
            timeout_ms=self.config.get("playwright_timeout_ms", 30000),
            headless=self.config.get("playwright_headless", True),
        )

        self._site_states: Dict[str, str] = {}
        self._consecutive_failures: Dict[str, int] = {}
        self._recovery_probes: Dict[str, Dict[str, int]] = {}
        self._refresh_tasks: Dict[str, asyncio.Task] = {}
        self._refresh_failures: Dict[str, int] = {}
        self._next_refresh_allowed_at: Dict[str, float] = {}

    async def fetch_content(
        self,
        url: str,
        custom_selector: str = None,
        skip_validation: bool = False,
        clean_links: bool = False,
        page_type: str = None,
    ) -> Optional[str]:
        """按页面类型路由抓取策略，兼容旧签名。"""
        page_type = page_type or self._infer_page_type(url)

        if page_type in {"book_info", "chapter_list"}:
            return await self._fetch_info_or_list(url, clean_links=clean_links, skip_validation=skip_validation)

        if page_type == "chapter_content":
            return await self._fetch_chapter_content(
                url,
                custom_selector=custom_selector,
                skip_validation=skip_validation,
                clean_links=clean_links,
            )

        return await super().fetch_content(
            url,
            custom_selector=custom_selector,
            skip_validation=skip_validation,
            clean_links=clean_links,
        )

    async def _fetch_info_or_list(self, url: str, clean_links: bool, skip_validation: bool) -> Optional[str]:
        content = await self._fetch_with_jina(url, clean_links=clean_links)
        if content and (self._validate_content(content) or skip_validation):
            return content

        # Jina 失败时回退旧流程，避免中断
        return await super().fetch_content(url, skip_validation=skip_validation, clean_links=clean_links)

    async def _fetch_chapter_content(
        self,
        url: str,
        custom_selector: str = None,
        skip_validation: bool = False,
        clean_links: bool = False,
    ) -> Optional[str]:
        site = self._extract_site_name(url)
        state = self._site_states.get(site, "normal")

        if self.force_jina:
            return await self._fetch_with_jina(url, clean_links=clean_links)

        if state == "degraded":
            await self._ensure_cookie_refresh(site)
            return await self._fetch_with_jina(url, clean_links=clean_links)

        direct_content, direct_status = await self._fetch_chapter_direct(url, custom_selector=custom_selector)

        if direct_content and (self._validate_content(direct_content) or skip_validation):
            self._record_direct_success(site)
            return direct_content

        self._record_direct_failure(site, direct_status)

        if TRAFILATURA_AVAILABLE:
            content = await self._fetch_with_trafilatura(url)
            if content and (self._validate_content(content) or skip_validation):
                return content

        return await self._fetch_with_jina(url, clean_links=clean_links)

    async def _fetch_chapter_direct(self, url: str, custom_selector: str = None) -> Tuple[Optional[str], Optional[int]]:
        session = await self._get_session()
        site = self._extract_site_name(url)
        headers = {"User-Agent": random.choice(self.ua_pool)}

        if self.cookie_manager:
            cookie_row = self.cookie_manager.get_valid_cookie(site)
            if cookie_row:
                user_agent = cookie_row.get("user_agent")
                if user_agent:
                    headers["User-Agent"] = user_agent
                cookie_header = self.cookie_manager.to_cookie_header(cookie_row)
                if cookie_header:
                    headers["Cookie"] = cookie_header

        try:
            async with session.get(url, headers=headers) as resp:
                status = resp.status
                if status != 200:
                    return None, status

                html = await resp.text(encoding="utf-8", errors="ignore")
                if self._is_blocked(html):
                    return None, 403

                soup = BeautifulSoup(html, "lxml")
                if custom_selector:
                    content_div = soup.select_one(custom_selector)
                else:
                    content_div = (
                        soup.select_one("#content")
                        or soup.select_one(".content")
                        or soup.select_one(".article-content")
                        or soup.select_one(".txt")
                        or soup.select_one("article")
                    )

                if not content_div:
                    return None, status

                text = content_div.get_text(separator="\n")
                return self._clean_content(text), status

        except (aiohttp.ClientError, asyncio.TimeoutError):
            return None, None
        except Exception:
            return None, None

    def _infer_page_type(self, url: str) -> str:
        path = urlparse(url).path
        if "/book/" in path and path.endswith(".htm"):
            return "book_info"
        if "/book/" in path and path.endswith("/"):
            return "chapter_list"
        if "/txt/" in path:
            return "chapter_content"
        return "unknown"

    def _extract_site_name(self, url: str) -> str:
        host = urlparse(url).netloc.lower()
        if "69shuba.com" in host:
            return "69shuba"
        return host

    def _record_direct_success(self, site: str):
        self._consecutive_failures[site] = 0

        if self._site_states.get(site) == "recovering":
            probe = self._recovery_probes.setdefault(site, {"total": 0, "success": 0})
            probe["total"] += 1
            probe["success"] += 1
            self._evaluate_recovery(site)

    def _record_direct_failure(self, site: str, status: Optional[int]):
        failures = self._consecutive_failures.get(site, 0) + 1
        self._consecutive_failures[site] = failures

        if self._site_states.get(site) == "recovering":
            probe = self._recovery_probes.setdefault(site, {"total": 0, "success": 0})
            probe["total"] += 1
            self._evaluate_recovery(site)

        if failures >= CF_DEGRADE_THRESHOLD:
            self._site_states[site] = "degraded"
            logger.warning("Site %s switched to degraded after %s failures (last_status=%s)", site, failures, status)
            asyncio.create_task(self._ensure_cookie_refresh(site))

    def _evaluate_recovery(self, site: str):
        probe = self._recovery_probes.get(site)
        if not probe:
            return

        total = probe["total"]
        if total < CF_RECOVERY_PROBE_SIZE:
            return

        success_rate = probe["success"] / max(total, 1)
        if success_rate >= CF_RECOVERY_SUCCESS_RATE:
            self._site_states[site] = "normal"
            self._consecutive_failures[site] = 0
            logger.info("Site %s recovered to normal with probe success_rate=%.2f", site, success_rate)
        else:
            self._site_states[site] = "degraded"
            logger.warning("Site %s remains degraded with probe success_rate=%.2f", site, success_rate)

        self._recovery_probes.pop(site, None)

    async def _ensure_cookie_refresh(self, site: str):
        loop = asyncio.get_running_loop()
        now = loop.time()
        if now < self._next_refresh_allowed_at.get(site, 0):
            return None

        existing = self._refresh_tasks.get(site)
        if existing and not existing.done():
            return await existing

        task = asyncio.create_task(self._refresh_cookie_internal(site))
        self._refresh_tasks[site] = task
        try:
            return await task
        finally:
            current = self._refresh_tasks.get(site)
            if current is task:
                self._refresh_tasks.pop(site, None)

    async def _refresh_cookie_internal(self, site: str):
        if not self.cookie_manager:
            return None

        site_cfg = self.sites_config.get(site, {})
        base_url = site_cfg.get("base_url")
        if not base_url:
            logger.warning("Missing base_url config for site=%s, skip cookie refresh", site)
            return None

        try:
            cookie_data = await self.playwright_client.refresh_site_cookie(site=site, base_url=base_url)
            self.cookie_manager.save_cookie(
                site=site,
                cookie_jar=cookie_data["cookie_jar"],
                user_agent=cookie_data.get("user_agent", ""),
                expires_at=cookie_data.get("expires_at"),
            )
            self._site_states[site] = "recovering"
            self._recovery_probes[site] = {"total": 0, "success": 0}
            self._refresh_failures[site] = 0
            self._next_refresh_allowed_at[site] = 0
            logger.info("Cookie refresh succeeded for site=%s", site)
            return cookie_data
        except Exception as e:
            failures = self._refresh_failures.get(site, 0) + 1
            self._refresh_failures[site] = failures
            # 失败退避：10, 20, 40, 80, 160, 300...
            backoff = min(300, 10 * (2 ** (failures - 1)))
            self._next_refresh_allowed_at[site] = asyncio.get_running_loop().time() + backoff
            logger.warning("Cookie refresh failed for site=%s: %s", site, e)
            return None
