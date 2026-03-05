# -*- coding: utf-8 -*-
"""Cloudflare Cookie 管理。"""

import json
from datetime import datetime, timezone
from typing import Dict, Optional


class CookieManager:
    """管理站点 cookie 的存储、读取、失效。"""

    def __init__(self, db):
        self.db = db

    def get_valid_cookie(self, site: str) -> Optional[Dict]:
        row = self.db.get_active_site_cookie(site)
        if not row:
            return None

        expires_at = row.get("expires_at")
        if expires_at and self._is_expired(expires_at):
            self.mark_invalid(site)
            return None

        try:
            row["cookies"] = json.loads(row.get("cookie_jar") or "[]")
        except json.JSONDecodeError:
            self.mark_invalid(site)
            return None

        return row

    def save_cookie(self, site: str, cookie_jar: str, user_agent: str, expires_at: Optional[str]):
        self.db.save_site_cookie(site, cookie_jar, user_agent, expires_at)

    def mark_invalid(self, site: str):
        self.db.mark_site_cookie_invalid(site)

    def to_cookie_header(self, cookie_row: Dict) -> str:
        cookies = cookie_row.get("cookies") or []
        pairs = []
        for item in cookies:
            name = item.get("name")
            value = item.get("value")
            if name and value is not None:
                pairs.append(f"{name}={value}")
        return "; ".join(pairs)

    def _is_expired(self, value: str) -> bool:
        # 支持 `YYYY-MM-DD HH:MM:SS` 和 ISO 格式
        try:
            dt = datetime.fromisoformat(value.replace(" ", "T"))
        except ValueError:
            return False

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        return dt < datetime.now(timezone.utc)
