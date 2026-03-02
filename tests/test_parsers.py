"""
Unit tests for parsers module
"""
import unittest
from unittest.mock import Mock, patch, MagicMock
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.parsers import ExampleParser, GenericParser, get_parser


class MockSoup:
    """Mock BeautifulSoup for testing"""

    def __init__(self, html):
        self.html = html
        self.elements = []

    def select_one(self, selector):
        """Mock select_one"""
        if selector == 'h1.novel-title':
            return MockElem("Test Novel Title")
        elif selector == '.novel-author':
            return MockElem("Test Author")
        elif selector == '.novel-description':
            return MockElem("Test Description")
        return None

    def select(self, selector):
        """Mock select for chapter list"""
        if selector == '.chapter-list a':
            return [
                MockLink("Chapter 1", "http://example.com/ch1"),
                MockLink("Chapter 2", "http://example.com/ch2"),
            ]
        return []


class MockElem:
    """Mock element"""
    def __init__(self, text):
        self.text = text

    def get_text(self, strip=True):
        return self.text


class MockLink:
    """Mock link element"""
    def __init__(self, text, href):
        self.text = text
        self._href = href

    def get(self, attr):
        if attr == 'href':
            return self._href
        return None

    def get_text(self, strip=True):
        return self.text


class TestExampleParser(unittest.TestCase):
    """Test ExampleParser"""

    def setUp(self):
        """Set up test parser"""
        self.spider = Mock()
        self.parser = ExampleParser("http://example.com", self.spider)

    @patch('src.parsers.BeautifulSoup')
    def test_get_novel_info(self, mock_bs):
        """Test getting novel info"""
        mock_soup = MockSoup("")
        mock_bs.return_value = mock_soup

        self.spider.fetch_soup = Mock(return_value=mock_soup)

        info = self.parser.get_novel_info()

        self.assertEqual(info['title'], "Test Novel Title")
        self.assertEqual(info['author'], "Test Author")
        self.assertEqual(info['description'], "Test Description")

    def test_get_chapter_list(self):
        """Test getting chapter list"""
        mock_soup = MockSoup("")
        self.spider.fetch_soup = Mock(return_value=mock_soup)

        chapters = self.parser.get_chapter_list()

        self.assertEqual(len(chapters), 2)
        self.assertEqual(chapters[0]['title'], "Chapter 1")
        self.assertEqual(chapters[1]['url'], "http://example.com/ch2")


class TestGenericParser(unittest.TestCase):
    """Test GenericParser"""

    def setUp(self):
        """Set up test parser"""
        self.spider = Mock()
        self.parser = GenericParser("http://example.com", self.spider)

    def test_initialization(self):
        """Test parser initialization"""
        self.assertEqual(self.parser.url, "http://example.com")
        self.assertIsNone(self.parser._soup)


class TestGetParser(unittest.TestCase):
    """Test get_parser function"""

    def test_get_example_parser(self):
        """Test getting ExampleParser"""
        spider = Mock()
        parser = get_parser('example', 'http://example.com', spider)
        self.assertIsInstance(parser, ExampleParser)

    def test_get_generic_parser_default(self):
        """Test default to GenericParser for unknown type"""
        spider = Mock()
        parser = get_parser('unknown', 'http://example.com', spider)
        self.assertIsInstance(parser, GenericParser)


if __name__ == '__main__':
    unittest.main()
