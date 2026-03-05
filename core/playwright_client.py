# -*- coding: utf-8 -*-
"""Playwright 客户端：用于刷新站点 Cookie。"""

import json
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class PlaywrightClient:
    def __init__(self, timeout_ms: int = 30000, headless: bool = True):
        self.timeout_ms = timeout_ms
        self.headless = headless

    async def refresh_site_cookie(self, site: str, base_url: str) -> Dict[str, Optional[str]]:
        try:
            from playwright.async_api import async_playwright
        except ImportError as e:
            raise RuntimeError("Playwright 未安装，请先安装 playwright 并执行 playwright install chromium") from e

        cookies, user_agent = await self._fetch_with_mode(
            async_playwright,
            base_url=base_url,
            headless=self.headless,
            wait_ms=2000,
        )

        if not cookies and self.headless:
            logger.info("Headless cookie refresh returned empty cookies, retry with headed mode: site=%s", site)
            logger.info("Please complete Cloudflare verification in the opened browser window if prompted.")
            cookies, user_agent = await self._fetch_with_mode(
                async_playwright,
                base_url=base_url,
                headless=False,
                wait_ms=20000,
            )

        if not cookies:
            raise RuntimeError(f"未获取到 cookie: site={site}")

        expires_at = self._infer_expires_at(cookies)
        return {
            "site": site,
            "cookie_jar": json.dumps(cookies, ensure_ascii=False),
            "user_agent": user_agent,
            "expires_at": expires_at,
        }

    async def _fetch_with_mode(self, async_playwright, base_url: str, headless: bool, wait_ms: int):
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=headless)
            context = await browser.new_context()
            page = await context.new_page()

            try:
                await page.goto(base_url, wait_until="domcontentloaded", timeout=self.timeout_ms)
                await page.wait_for_timeout(wait_ms)
                cookies: List[Dict] = await context.cookies(base_url)
                user_agent = await page.evaluate("() => navigator.userAgent")
                return cookies, user_agent
            finally:
                await context.close()
                await browser.close()

    def _infer_expires_at(self, cookies: List[Dict]) -> Optional[str]:
        # 取最早的有效到期时间，便于保守失效
        expires = [c.get("expires") for c in cookies if isinstance(c.get("expires"), (int, float)) and c.get("expires", 0) > 0]
        if not expires:
            return None

        ts = min(expires)
        return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
