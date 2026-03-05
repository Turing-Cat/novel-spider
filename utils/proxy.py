# -*- coding: utf-8 -*-
"""代理管理（预留）"""

import random
from typing import List, Optional


class ProxyManager:
    """代理管理器"""

    def __init__(self, proxies: List[str] = None):
        self.proxies = proxies or []
        self._failed_proxies = set()

    def get(self) -> Optional[str]:
        """获取可用代理"""
        available = [p for p in self.proxies if p not in self._failed_proxies]
        if not available:
            # 重置失败列表
            self._failed_proxies.clear()
            available = self.proxies

        return random.choice(available) if available else None

    def mark_failed(self, proxy: str):
        """标记代理失败"""
        self._failed_proxies.add(proxy)

    def mark_success(self, proxy: str):
        """标记代理成功"""
        self._failed_proxies.discard(proxy)

    def add(self, proxy: str):
        """添加代理"""
        if proxy not in self.proxies:
            self.proxies.append(proxy)
