# -*- coding: utf-8 -*-
"""网站爬虫工厂"""

from typing import Dict
from core.spider import BaseSiteSpider
from core.fetcher import ContentFetcher


# 网站爬虫映射
_SPIDER_REGISTRY: Dict[str, type] = {}


def register_spider(site_name: str):
    """注册网站爬虫"""
    def decorator(cls: type):
        _SPIDER_REGISTRY[site_name] = cls
        return cls
    return decorator


def get_spider(site_name: str, fetcher: ContentFetcher, config: Dict = None) -> BaseSiteSpider:
    """获取网站爬虫实例"""
    spider_cls = _SPIDER_REGISTRY.get(site_name)
    if not spider_cls:
        raise ValueError(f"Unknown site: {site_name}")
    return spider_cls(fetcher, config)


# 导入具体实现以触发注册
from .site_69shuba import Shu69Spider
