"""
Unit tests for spider module
"""
import unittest
from unittest.mock import Mock, patch, MagicMock, call
import sys
import os
import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.spider import NovelSpider, RequestError


class TestNovelSpider(unittest.TestCase):
    """Test NovelSpider class"""

    def setUp(self):
        """Set up test spider"""
        self.config = Mock()
        self.config.delay = 0
        self.config.timeout = 10
        self.config.retry = 2
        self.config.user_agents = ["Test-Agent"]
        self.config.proxy = None

        self.logger = Mock()

    def test_spider_initialization(self):
        """Test spider initialization"""
        spider = NovelSpider(config=self.config, logger=self.logger)
        self.assertIsNotNone(spider.session)
        spider.close()

    def test_fetch_success(self):
        """Test successful fetch"""
        # Mock response
        mock_response = Mock()
        mock_response.content = "<html>Test content</html>".encode('utf-8')
        mock_response.status_code = 200
        mock_response.raise_for_status = Mock()

        spider = NovelSpider(config=self.config, logger=self.logger)

        # Patch the session.request method
        with patch.object(spider.session, 'request', return_value=mock_response):
            result = spider.fetch("http://example.com")

        self.assertIn("Test content", result)
        spider.close()

    def test_fetch_retry_on_failure(self):
        """Test retry mechanism on failure"""
        # First call fails with requests exception, second succeeds
        mock_response_fail = Mock()
        mock_response_fail.status_code = 500
        http_error = requests.HTTPError("Connection error")
        http_error.response = mock_response_fail
        mock_response_fail.raise_for_status.side_effect = http_error

        mock_response_success = Mock()
        mock_response_success.content = "<html>Success</html>".encode('utf-8')
        mock_response_success.status_code = 200
        mock_response_success.raise_for_status = Mock()

        spider = NovelSpider(config=self.config, logger=self.logger)

        # Patch the session.request method with side_effect
        with patch.object(spider.session, 'request', side_effect=[mock_response_fail, mock_response_success]):
            result = spider.fetch("http://example.com")

        self.assertIn("Success", result)
        spider.close()


class TestRequestError(unittest.TestCase):
    """Test RequestError exception"""

    def test_request_error_creation(self):
        """Test RequestError can be created"""
        error = RequestError("Test error")
        self.assertEqual(str(error), "Test error")


if __name__ == '__main__':
    unittest.main()
