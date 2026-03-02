"""
Website-specific parsers for different novel sites
Extend BaseParser to add support for new websites
"""
from typing import Dict, Any, List, Optional
from bs4 import BeautifulSoup, Tag

from .spider import BaseParser, NovelSpider, ParseError
from .utils import safe_filename


class ExampleParser(BaseParser):
    """
    Example parser template - implements a generic structure
    Modify this template to match your target website
    """

    # Website-specific selectors - modify these for your target site
    SELECTORS = {
        'title': 'h1.novel-title',           # Novel title selector
        'author': '.novel-author',           # Author selector
        'description': '.novel-description', # Description selector
        'chapter_list': '.chapter-list a',   # Chapter link selector
        'chapter_title': '.chapter-title',   # Chapter title selector
        'chapter_content': '.chapter-content'  # Chapter content selector
    }

    def get_novel_info(self) -> Dict[str, Any]:
        """
        Get novel information from the main page

        Returns:
            Dictionary with title, author, description
        """
        soup = self.spider.fetch_soup(self.url)

        # Extract title
        title_elem = soup.select_one(self.SELECTORS['title'])
        if not title_elem:
            raise ParseError(f"Title not found at {self.url}")
        title = title_elem.get_text(strip=True)

        # Extract author
        author = "Unknown"
        author_elem = soup.select_one(self.SELECTORS['author'])
        if author_elem:
            author = author_elem.get_text(strip=True)

        # Extract description
        description = ""
        desc_elem = soup.select_one(self.SELECTORS['description'])
        if desc_elem:
            description = desc_elem.get_text(strip=True)

        return {
            'title': title,
            'author': author,
            'description': description,
            'url': self.url
        }

    def get_chapter_list(self) -> List[Dict[str, Any]]:
        """
        Get list of all chapters

        Returns:
            List of dictionaries with title and url for each chapter
        """
        soup = self.spider.fetch_soup(self.url)

        chapters = []
        chapter_links = soup.select(self.SELECTORS['chapter_list'])

        if not chapter_links:
            raise ParseError(f"No chapters found at {self.url}")

        for idx, link in enumerate(chapter_links, start=1):
            chapter_url = link.get('href')
            chapter_title = link.get_text(strip=True)

            # Handle relative URLs
            if chapter_url and not chapter_url.startswith('http'):
                from urllib.parse import urljoin
                chapter_url = urljoin(self.url, chapter_url)

            chapters.append({
                'index': idx,
                'title': chapter_title,
                'url': chapter_url
            })

        return chapters

    def get_chapter_content(self, chapter_url: str) -> str:
        """
        Get chapter content from chapter page

        Args:
            chapter_url: URL of the chapter page

        Returns:
            Chapter content as cleaned text
        """
        soup = self.spider.fetch_soup(chapter_url)

        content_elem = soup.select_one(self.SELECTORS['chapter_content'])
        if not content_elem:
            raise ParseError(f"Chapter content not found at {chapter_url}")

        # Get text content and clean it
        content = self._clean_content(content_elem)

        return content

    def _clean_content(self, element: Tag) -> str:
        """
        Clean and format chapter content

        Args:
            element: BeautifulSoup element containing content

        Returns:
            Cleaned text content
        """
        # Remove script and style elements
        for script in element(['script', 'style']):
            script.decompose()

        # Get text
        text = element.get_text(separator='\n')

        # Clean up whitespace
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        content = '\n\n'.join(lines)

        return content


class GenericParser(BaseParser):
    """
    Generic parser that attempts to auto-detect structure
    Useful when the specific selectors are unknown
    """

    def __init__(self, url: str, spider: NovelSpider = None):
        super().__init__(url, spider)
        self._soup: Optional[BeautifulSoup] = None

    def _get_page(self) -> BeautifulSoup:
        """Lazy load the main page"""
        if self._soup is None:
            self._soup = self.spider.fetch_soup(self.url)
        return self._soup

    def get_novel_info(self) -> Dict[str, Any]:
        """Auto-detect novel information"""
        soup = self._get_page()

        # Try common title selectors
        title = None
        for selector in ['h1', '.book-title', '.novel-title', '#title']:
            elem = soup.select_one(selector)
            if elem:
                title = elem.get_text(strip=True)
                break

        if not title:
            title = safe_filename(self.url)

        # Try common author selectors
        author = "Unknown"
        for selector in ['.author', '.writer', '.book-author']:
            elem = soup.select_one(selector)
            if elem:
                author = elem.get_text(strip=True)
                break

        # Try common description selectors
        description = ""
        for selector in ['.description', '.summary', '.intro', '#description']:
            elem = soup.select_one(selector)
            if elem:
                description = elem.get_text(strip=True)
                break

        return {
            'title': title,
            'author': author,
            'description': description,
            'url': self.url
        }

    def get_chapter_list(self) -> List[Dict[str, Any]]:
        """Auto-detect chapter list"""
        soup = self._get_page()

        chapters = []

        # Try common chapter list patterns
        chapter_selectors = [
            '.chapter-list a',
            '.chapters a',
            '#chapters a',
            'a[href*="chapter"]',
            '.catalog a'
        ]

        chapter_links = []
        for selector in chapter_selectors:
            links = soup.select(selector)
            if links and len(links) > 5:  # Assume valid if has many links
                chapter_links = links
                break

        for idx, link in enumerate(chapter_links, start=1):
            chapter_url = link.get('href')
            chapter_title = link.get_text(strip=True)

            if not chapter_url:
                continue

            if not chapter_url.startswith('http'):
                from urllib.parse import urljoin
                chapter_url = urljoin(self.url, chapter_url)

            chapters.append({
                'index': idx,
                'title': chapter_title,
                'url': chapter_url
            })

        if not chapters:
            raise ParseError(f"Could not auto-detect chapters at {self.url}")

        return chapters

    def get_chapter_content(self, chapter_url: str) -> str:
        """Auto-detect chapter content"""
        soup = self.spider.fetch_soup(chapter_url)

        # Try common content selectors
        content_selectors = [
            '.chapter-content',
            '.content',
            '#content',
            '.text-content',
            'article'
        ]

        content_elem = None
        for selector in content_selectors:
            elem = soup.select_one(selector)
            if elem:
                content_elem = elem
                break

        if not content_elem:
            # Fallback: get the largest text block
            candidates = []
            for elem in soup.find_all(['div', 'article', 'section']):
                text = elem.get_text(strip=True)
                if len(text) > 200:  # Assume chapter content is long
                    candidates.append((elem, len(text)))

            if candidates:
                content_elem = max(candidates, key=lambda x: x[1])[0]

        if not content_elem:
            raise ParseError(f"Could not find chapter content at {chapter_url}")

        # Clean content
        for script in content_elem(['script', 'style', 'nav', 'footer']):
            script.decompose()

        text = content_elem.get_text(separator='\n')
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        content = '\n\n'.join(lines)

        return content


# Registry of available parsers
PARSERS = {
    'example': ExampleParser,
    'generic': GenericParser,
}


def get_parser(parser_type: str, url: str, spider: NovelSpider) -> BaseParser:
    """
    Get parser instance by type

    Args:
        parser_type: Parser type name
        url: Novel URL
        spider: NovelSpider instance

    Returns:
        Parser instance
    """
    parser_class = PARSERS.get(parser_type, GenericParser)
    return parser_class(url, spider)
