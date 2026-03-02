"""
Spider base class with retry mechanism and request handling
"""
import time
import random
import requests
from typing import Optional, Dict, Any, List
from abc import ABC, abstractmethod
from functools import wraps
from bs4 import BeautifulSoup

from .config import Config
from .logger import NovelSpiderLogger
from .utils import (
    random_user_agent,
    detect_encoding,
    retry_on_failure as utils_retry
)


class RequestError(Exception):
    """Base exception for request errors"""
    pass


class ParseError(Exception):
    """Exception for parsing errors"""
    pass


def retry_request(max_retries: int = None, delay: float = None):
    """
    Decorator for retrying HTTP requests

    Args:
        max_retries: Maximum retry attempts (from config if None)
        delay: Delay between requests (from config if None)
    """
    def decorator(func):
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            # Use config values if not specified
            _max_retries = max_retries if max_retries is not None else self.config.retry
            _delay = delay if delay is not None else self.config.delay

            last_error = None

            for attempt in range(_max_retries):
                try:
                    result = func(self, *args, **kwargs)
                    # Success - sleep before returning
                    time.sleep(_delay + random.uniform(0, 0.5))
                    return result

                except (requests.RequestException, RequestError) as e:
                    last_error = e
                    if attempt < _max_retries - 1:
                        wait_time = _delay * (2 ** attempt) + random.uniform(0, 1)
                        self.logger.warning(
                            f"Request failed (attempt {attempt + 1}/{_max_retries}): {e}. "
                            f"Retrying in {wait_time:.2f}s..."
                        )
                        time.sleep(wait_time)
                    else:
                        self.logger.error(f"All { _max_retries} attempts failed: {e}")

            raise last_error if last_error else RequestError("Unknown error")

        return wrapper
    return decorator


class NovelSpider(ABC):
    """
    Base class for novel spiders with retry mechanism,
    random user-agent, and request interval control
    """

    def __init__(self, config: Config = None, logger: NovelSpiderLogger = None):
        """
        Initialize spider

        Args:
            config: Configuration object
            logger: Logger object
        """
        self.config = config or Config()
        self.logger = logger or NovelSpiderLogger(config=self.config)

        # Session for persistent connections
        self.session = requests.Session()
        self.session.headers.update({
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })

    @retry_request()
    def fetch(
        self,
        url: str,
        method: str = 'GET',
        params: Dict = None,
        data: Dict = None,
        headers: Dict = None,
        timeout: int = None
    ) -> str:
        """
        Fetch URL and return decoded HTML content

        Args:
            url: Target URL
            method: HTTP method (GET, POST)
            params: URL parameters
            data: Request body data
            headers: Additional headers
            timeout: Request timeout

        Returns:
            Decoded HTML content as string
        """
        if timeout is None:
            timeout = self.config.timeout

        # Prepare headers with random user agent
        request_headers = self.session.headers.copy()
        request_headers['User-Agent'] = random_user_agent(self.config.user_agents)

        if headers:
            request_headers.update(headers)

        # Prepare proxy if configured
        proxies = None
        if self.config.proxy:
            proxies = self.config.proxy

        self.logger.debug(f"Fetching: {url}")

        try:
            response = self.session.request(
                method=method,
                url=url,
                params=params,
                data=data,
                headers=request_headers,
                proxies=proxies,
                timeout=timeout
            )
            response.raise_for_status()

            # Detect and decode content
            content = response.content
            encoding = detect_encoding(content)

            try:
                return content.decode(encoding)
            except UnicodeDecodeError:
                # Fallback to common encodings
                for fallback_encoding in ['utf-8', 'gbk', 'gb2312', 'big5']:
                    try:
                        return content.decode(fallback_encoding)
                    except UnicodeDecodeError:
                        continue
                raise RequestError(f"Failed to decode content with detected encoding: {encoding}")

        except requests.Timeout as e:
            raise RequestError(f"Request timeout: {url}")
        except requests.HTTPError as e:
            raise RequestError(f"HTTP error {e.response.status_code}: {url}")
        except requests.RequestException as e:
            raise RequestError(f"Request failed: {e}")

    @retry_request()
    def fetch_soup(
        self,
        url: str,
        parser: str = 'html.parser',
        **kwargs
    ) -> BeautifulSoup:
        """
        Fetch URL and return BeautifulSoup object

        Args:
            url: Target URL
            parser: BeautifulSoup parser (html.parser, lxml, html5lib)
            **kwargs: Additional arguments for fetch()

        Returns:
            BeautifulSoup object
        """
        html = self.fetch(url, **kwargs)
        return BeautifulSoup(html, parser)

    def close(self) -> None:
        """Close the session"""
        self.session.close()

    def __enter__(self):
        """Context manager entry"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.close()


class BaseParser(ABC):
    """
    Base class for website-specific parsers
    """

    def __init__(self, url: str, spider: NovelSpider = None):
        """
        Initialize parser

        Args:
            url: Novel URL
            spider: NovelSpider instance for fetching
        """
        self.url = url
        self.spider = spider

    @abstractmethod
    def get_novel_info(self) -> Dict[str, Any]:
        """
        Get novel information

        Returns:
            Dictionary with keys: title, author, description, cover_url
        """
        pass

    @abstractmethod
    def get_chapter_list(self) -> List[Dict[str, Any]]:
        """
        Get list of chapters

        Returns:
            List of chapter dictionaries: [{'title': str, 'url': str}, ...]
        """
        pass

    @abstractmethod
    def get_chapter_content(self, chapter_url: str) -> str:
        """
        Get chapter content

        Args:
            chapter_url: Chapter URL

        Returns:
            Chapter content as string
        """
        pass

    def parse(self) -> Dict[str, Any]:
        """
        Parse entire novel

        Returns:
            Dictionary with novel info and chapters
        """
        novel_info = self.get_novel_info()
        chapters = self.get_chapter_list()

        return {
            'info': novel_info,
            'chapters': chapters,
            'url': self.url
        }
