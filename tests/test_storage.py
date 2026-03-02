"""
Unit tests for storage module
"""
import unittest
import tempfile
import shutil
import os
import json

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.storage import Storage, ProgressTracker
from src.config import Config


class TestStorage(unittest.TestCase):
    """Test Storage class"""

    def setUp(self):
        """Set up test storage"""
        self.test_dir = tempfile.mkdtemp()
        self.config = Mock()
        self.config.novels_dir = os.path.join(self.test_dir, 'novels')
        self.config.progress_dir = os.path.join(self.test_dir, 'progress')
        self.config.storage_formats = ['txt', 'json']
        self.config.merge_txt = True

    def tearDown(self):
        """Clean up test directory"""
        shutil.rmtree(self.test_dir)

    def test_create_novel_directory(self):
        """Test novel directory creation"""
        storage = Storage(config=self.config)
        novel_dir = storage._get_novel_dir("Test Novel")

        self.assertTrue(os.path.exists(novel_dir))
        self.assertIn("Test_Novel", novel_dir)

    def test_save_json(self):
        """Test JSON saving"""
        storage = Storage(config=self.config)
        novel_data = {
            'info': {'title': 'Test Novel', 'author': 'Test Author'},
            'chapters': [{'title': 'Chapter 1', 'content': 'Content'}]
        }

        path = storage.save_json("Test Novel", novel_data)

        self.assertTrue(os.path.exists(path))
        with open(path, 'r', encoding='utf-8') as f:
            loaded = json.load(f)
            self.assertEqual(loaded['info']['title'], 'Test Novel')


class TestProgressTracker(unittest.TestCase):
    """Test ProgressTracker class"""

    def setUp(self):
        """Set up test progress tracker"""
        self.test_dir = tempfile.mkdtemp()
        self.tracker = ProgressTracker(
            progress_dir=self.test_dir,
            novel_id="test_novel"
        )

    def tearDown(self):
        """Clean up test directory"""
        shutil.rmtree(self.test_dir)

    def test_initial_progress(self):
        """Test initial progress state"""
        self.assertEqual(len(self.tracker.completed_chapters), 0)
        self.assertEqual(self.tracker.total_chapters, 0)
        self.assertEqual(self.tracker.last_chapter_index, -1)

    def test_mark_completed(self):
        """Test marking chapter as completed"""
        self.tracker.set_total(10)
        self.tracker.mark_completed(0)
        self.tracker.mark_completed(5)

        self.assertTrue(self.tracker.is_completed(0))
        self.assertTrue(self.tracker.is_completed(5))
        self.assertFalse(self.tracker.is_completed(3))

    def test_progress_percentage(self):
        """Test progress percentage calculation"""
        self.tracker.set_total(10)
        self.tracker.mark_completed(0)
        self.tracker.mark_completed(1)
        self.tracker.mark_completed(2)

        self.assertEqual(self.tracker.get_progress_percentage(), 30.0)


class Mock:
    """Simple mock class"""
    def __init__(self):
        self.novels_dir = './novels'
        self.progress_dir = './progress'
        self.storage_formats = ['txt']
        self.merge_txt = True


if __name__ == '__main__':
    unittest.main()
