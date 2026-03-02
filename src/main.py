"""
Main application class for novel spider
Orchestrates the crawling, parsing, and storage process
"""
import time
from typing import List, Dict, Any, Optional
from tqdm import tqdm

from .config import Config
from .logger import NovelSpiderLogger
from .spider import NovelSpider
from .parsers import BaseParser, get_parser
from .storage import Storage, ProgressTracker
from .utils import calculate_eta


class NovelSpiderApp:
    """
    Main application for novel crawling
    Manages spider instances, parsers, and storage
    """

    def __init__(self, config_path: str = None):
        """
        Initialize application

        Args:
            config_path: Path to configuration file
        """
        self.config = Config(config_path)
        self.config.ensure_directories()

        self.logger = NovelSpiderLogger(config=self.config)
        self.storage = Storage(config=self.config, logger=self.logger)

        # Create spider instance
        self.spider = NovelSpider(config=self.config, logger=self.logger)

        # List of parsers to run
        self.parsers: List[BaseParser] = []

        self.logger.info("Novel Spider initialized")

    def add_parser(self, parser: BaseParser) -> None:
        """
        Add a parser to the crawling queue

        Args:
            parser: BaseParser instance
        """
        parser.spider = self.spider
        self.parsers.append(parser)
        self.logger.info(f"Added parser for: {parser.url}")

    def add_url(self, url: str, parser_type: str = 'generic') -> None:
        """
        Add a novel URL to crawl

        Args:
            url: Novel URL
            parser_type: Parser type to use
        """
        parser = get_parser(parser_type, url, self.spider)
        self.add_parser(parser)

    def run_parser(self, parser: BaseParser) -> Dict[str, Any]:
        """
        Run a single parser to crawl a novel

        Args:
            parser: BaseParser instance

        Returns:
            Novel data dictionary
        """
        self.logger.info(f"Starting to parse: {parser.url}")

        # Get novel info
        novel_info = parser.get_novel_info()
        self.logger.info(f"Found novel: {novel_info['title']} by {novel_info['author']}")

        # Get chapter list
        chapters = parser.get_chapter_list()
        total_chapters = len(chapters)

        # Apply max chapters limit
        if self.config.max_chapters and total_chapters > self.config.max_chapters:
            chapters = chapters[:self.config.max_chapters]
            total_chapters = self.config.max_chapters
            self.logger.info(f"Limited to {self.config.max_chapters} chapters")

        self.logger.info(f"Found {total_chapters} chapters")

        # Initialize progress tracker
        progress = ProgressTracker(
            progress_dir=self.config.progress_dir,
            novel_id=novel_info['title'],
            logger=self.logger
        )
        progress.set_total(total_chapters)

        # Check for existing progress
        start_index = 0
        if progress.last_chapter_index >= 0:
            start_index = progress.last_chapter_index + 1
            self.logger.info(f"Resuming from chapter {start_index + 1}")

        # Download chapters
        downloaded_chapters = []

        # Add already completed chapters
        for idx in range(start_index):
            chapter_data = {
                'index': idx + 1,
                'title': chapters[idx]['title'],
                'url': chapters[idx]['url'],
                'content': ''  # Content will be loaded from saved files if needed
            }
            downloaded_chapters.append(chapter_data)

        start_time = time.time()

        # Download new chapters with progress bar
        with tqdm(total=total_chapters, initial=start_index, desc="Downloading") as pbar:
            for idx in range(start_index, total_chapters):
                chapter = chapters[idx]

                try:
                    # Get chapter content
                    content = parser.get_chapter_content(chapter['url'])

                    chapter_data = {
                        'index': idx + 1,
                        'title': chapter['title'],
                        'url': chapter['url'],
                        'content': content
                    }
                    downloaded_chapters.append(chapter_data)

                    # Mark as completed
                    progress.mark_completed(idx)

                    # Update progress display
                    eta = calculate_eta(start_time, idx + 1 - start_index, total_chapters - start_index)
                    pbar.set_postfix({'ETA': eta, 'Title': chapter['title'][:20]})
                    pbar.update(1)

                    # Log progress periodically
                    if (idx + 1) % 10 == 0:
                        self.logger.log_progress(idx + 1, total_chapters)

                except Exception as e:
                    self.logger.error(f"Failed to download chapter {idx + 1}: {e}")
                    # Add placeholder for failed chapter
                    downloaded_chapters.append({
                        'index': idx + 1,
                        'title': chapter['title'],
                        'url': chapter['url'],
                        'content': f"[下载失败: {e}]"
                    })
                    pbar.update(1)

        # Compile novel data
        novel_data = {
            'info': novel_info,
            'chapters': downloaded_chapters,
            'url': parser.url,
            'total_chapters': total_chapters,
            'downloaded_at': time.strftime('%Y-%m-%d %H:%M:%S')
        }

        # Save novel
        self.logger.info(f"Saving novel: {novel_info['title']}")
        saved_paths = self.storage.save(novel_info['title'], novel_data)

        for path in saved_paths:
            self.logger.info(f"Saved to: {path}")

        self.logger.info(f"Completed: {novel_info['title']}")

        return novel_data

    def run(self) -> List[Dict[str, Any]]:
        """
        Run all parsers and return results

        Returns:
            List of novel data dictionaries
        """
        if not self.parsers:
            self.logger.warning("No parsers added. Use add_parser() or add_url() first.")
            return []

        results = []

        for parser in self.parsers:
            try:
                with self.spider:
                    novel_data = self.run_parser(parser)
                    results.append(novel_data)
            except Exception as e:
                self.logger.error(f"Failed to parse {parser.url}: {e}", exc_info=True)

        self.spider.close()
        return results

    def close(self) -> None:
        """Close resources"""
        self.spider.close()
        self.logger.info("Novel Spider closed")


def main():
    """Entry point for command-line usage"""
    import argparse

    parser = argparse.ArgumentParser(description='Novel Spider - Crawl novels from web')
    parser.add_argument('url', nargs='+', help='Novel URL(s) to crawl')
    parser.add_argument('-c', '--config', default='config.yaml', help='Configuration file path')
    parser.add_argument('-p', '--parser', default='generic', help='Parser type to use')
    parser.add_argument('-v', '--verbose', action='store_true', help='Enable verbose logging')

    args = parser.parse_args()

    # Create app
    app = NovelSpiderApp(config_path=args.config)

    if args.verbose:
        app.config._config['log']['level'] = 'DEBUG'

    # Add URLs
    for url in args.url:
        app.add_url(url, parser_type=args.parser)

    # Run
    try:
        app.run()
    except KeyboardInterrupt:
        app.logger.info("Interrupted by user")
    finally:
        app.close()


if __name__ == '__main__':
    main()
