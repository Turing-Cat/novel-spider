"""
Storage module for saving novels to local files
Supports TXT and JSON formats with progress tracking
"""
import os
import json
from typing import Dict, Any, List, Optional
from datetime import datetime

from .config import Config
from .logger import NovelSpiderLogger
from .utils import safe_filename


class ProgressTracker:
    """Track download progress for resumption"""

    def __init__(self, progress_dir: str, novel_id: str, logger: NovelSpiderLogger = None):
        """
        Initialize progress tracker

        Args:
            progress_dir: Directory for progress files
            novel_id: Unique novel identifier
            logger: Logger instance
        """
        self.progress_dir = progress_dir
        self.novel_id = novel_id
        self.logger = logger or NovelSpiderLogger()
        self.progress_file = os.path.join(progress_dir, f"{safe_filename(novel_id)}.json")
        self._progress: Dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        """Load progress from file"""
        if os.path.exists(self.progress_file):
            try:
                with open(self.progress_file, 'r', encoding='utf-8') as f:
                    self._progress = json.load(f)
                self.logger.debug(f"Loaded progress for {self.novel_id}")
            except Exception as e:
                self.logger.warning(f"Failed to load progress: {e}")
                self._progress = {}
        else:
            self._progress = {
                'novel_id': self.novel_id,
                'created_at': datetime.now().isoformat(),
                'completed_chapters': [],
                'total_chapters': 0,
                'last_chapter_index': -1
            }

    def save(self) -> None:
        """Save progress to file"""
        self._progress['updated_at'] = datetime.now().isoformat()

        os.makedirs(self.progress_dir, exist_ok=True)
        try:
            with open(self.progress_file, 'w', encoding='utf-8') as f:
                json.dump(self._progress, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.logger.error(f"Failed to save progress: {e}")

    @property
    def completed_chapters(self) -> List[int]:
        """Get list of completed chapter indices"""
        return self._progress.get('completed_chapters', [])

    @property
    def total_chapters(self) -> int:
        """Get total chapters count"""
        return self._progress.get('total_chapters', 0)

    @property
    def last_chapter_index(self) -> int:
        """Get last completed chapter index"""
        return self._progress.get('last_chapter_index', -1)

    def set_total(self, total: int) -> None:
        """Set total chapters count"""
        self._progress['total_chapters'] = total
        self.save()

    def mark_completed(self, chapter_index: int) -> None:
        """Mark chapter as completed"""
        if chapter_index not in self._progress['completed_chapters']:
            self._progress['completed_chapters'].append(chapter_index)
            self._progress['last_chapter_index'] = chapter_index
            self.save()

    def is_completed(self, chapter_index: int) -> bool:
        """Check if chapter is completed"""
        return chapter_index in self._progress.get('completed_chapters', [])

    def get_progress_percentage(self) -> float:
        """Get progress as percentage"""
        total = self._progress.get('total_chapters', 0)
        if total == 0:
            return 0.0
        completed = len(self._progress.get('completed_chapters', []))
        return (completed / total) * 100

    def reset(self) -> None:
        """Reset progress"""
        self._progress = {
            'novel_id': self.novel_id,
            'created_at': datetime.now().isoformat(),
            'completed_chapters': [],
            'total_chapters': 0,
            'last_chapter_index': -1
        }
        self.save()


class Storage:
    """Storage manager for saving novels in multiple formats"""

    def __init__(self, config: Config = None, logger: NovelSpiderLogger = None):
        """
        Initialize storage

        Args:
            config: Configuration object
            logger: Logger instance
        """
        self.config = config or Config()
        self.logger = logger or NovelSpiderLogger(config=self.config)

        # Ensure directories exist
        self.config.ensure_directories()

    def _get_novel_dir(self, novel_title: str) -> str:
        """
        Get novel-specific directory path

        Args:
            novel_title: Novel title

        Returns:
            Directory path for novel
        """
        safe_title = safe_filename(novel_title)
        novel_dir = os.path.join(self.config.novels_dir, safe_title)
        os.makedirs(novel_dir, exist_ok=True)
        return novel_dir

    def save_txt(
        self,
        novel_title: str,
        chapters: List[Dict[str, Any]],
        novel_info: Dict[str, Any] = None
    ) -> str:
        """
        Save novel as TXT file(s)

        Args:
            novel_title: Novel title
            chapters: List of chapters with content
            novel_info: Novel metadata

        Returns:
            Path to saved file(s)
        """
        novel_dir = self._get_novel_dir(novel_title)
        safe_title = safe_filename(novel_title)

        if self.config.merge_txt:
            # Save as single merged file
            output_path = os.path.join(novel_dir, f"{safe_title}.txt")
            self._save_merged_txt(output_path, chapters, novel_info)
        else:
            # Save each chapter separately
            for chapter in chapters:
                filename = f"{chapter['index']:04d}_{safe_filename(chapter['title'])}.txt"
                output_path = os.path.join(novel_dir, filename)
                self._save_chapter_txt(output_path, chapter)

        self.logger.info(f"Saved TXT: {novel_dir}")
        return novel_dir

    def _save_merged_txt(
        self,
        output_path: str,
        chapters: List[Dict[str, Any]],
        novel_info: Dict[str, Any] = None
    ) -> None:
        """Save merged chapters to single TXT file"""
        with open(output_path, 'w', encoding='utf-8') as f:
            # Write header
            if novel_info:
                f.write(f"书名: {novel_info.get('title', '')}\n")
                f.write(f"作者: {novel_info.get('author', '')}\n")
                if novel_info.get('description'):
                    f.write(f"简介: {novel_info['description']}\n")
                f.write("\n" + "=" * 50 + "\n\n")

            # Write chapters
            for chapter in chapters:
                f.write(f"\n{chapter['title']}\n\n")
                f.write(chapter['content'])
                f.write("\n\n")

    def _save_chapter_txt(self, output_path: str, chapter: Dict[str, Any]) -> None:
        """Save single chapter to TXT file"""
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(f"{chapter['title']}\n\n")
            f.write(chapter['content'])

    def save_json(
        self,
        novel_title: str,
        novel_data: Dict[str, Any]
    ) -> str:
        """
        Save novel as JSON file

        Args:
            novel_title: Novel title
            novel_data: Complete novel data dictionary

        Returns:
            Path to saved file
        """
        novel_dir = self._get_novel_dir(novel_title)
        safe_title = safe_filename(novel_title)
        output_path = os.path.join(novel_dir, f"{safe_title}.json")

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(novel_data, f, ensure_ascii=False, indent=2)

        self.logger.info(f"Saved JSON: {output_path}")
        return output_path

    def save(
        self,
        novel_title: str,
        novel_data: Dict[str, Any]
    ) -> List[str]:
        """
        Save novel in configured formats

        Args:
            novel_title: Novel title
            novel_data: Complete novel data with info and chapters

        Returns:
            List of saved paths
        """
        saved_paths = []

        # Get format list from config
        formats = self.config.storage_formats

        if 'json' in formats:
            json_path = self.save_json(novel_title, novel_data)
            saved_paths.append(json_path)

        if 'txt' in formats:
            chapters = novel_data.get('chapters', [])
            info = novel_data.get('info', {})
            txt_path = self.save_txt(novel_title, chapters, info)
            saved_paths.append(txt_path)

        return saved_paths

    def save_chapter_incremental(
        self,
        novel_title: str,
        chapter: Dict[str, Any],
        index: int
    ) -> str:
        """
        Save single chapter incrementally (for large novels)

        Args:
            novel_title: Novel title
            chapter: Chapter data
            index: Chapter index

        Returns:
            Path to saved chapter file
        """
        novel_dir = self._get_novel_dir(novel_title)
        safe_title = safe_filename(novel_title)
        chapter_title = safe_filename(chapter.get('title', f'chapter_{index}'))

        filename = f"{index:04d}_{chapter_title}.txt"
        output_path = os.path.join(novel_dir, filename)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(f"{chapter['title']}\n\n")
            f.write(chapter['content'])

        return output_path

    def get_novel_dir(self, novel_title: str) -> str:
        """Get novel directory path"""
        return self._get_novel_dir(novel_title)
