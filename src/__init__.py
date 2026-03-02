"""
Novel Spider - A production-ready novel crawling framework
"""

__version__ = "1.0.0"
__author__ = "Turing-Cat"

from .config import Config
from .spider import NovelSpider, retry_request
from .parsers import BaseParser
from .storage import Storage
from .logger import setup_logger

__all__ = [
    'Config',
    'NovelSpider',
    'retry_request',
    'BaseParser',
    'Storage',
    'setup_logger',
]
