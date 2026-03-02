"""
Unit tests for utility functions
"""
import unittest
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.utils import safe_filename, format_chapter_title, truncate_text


class TestUtils(unittest.TestCase):
    """Test utility functions"""

    def test_safe_filename_basic(self):
        """Test basic filename sanitization"""
        self.assertEqual(safe_filename("normal.txt"), "normal.txt")
        self.assertEqual(safe_filename("file:with*bad?chars"), "file_with_bad_chars")

    def test_safe_filename_empty(self):
        """Test empty filename returns default"""
        self.assertEqual(safe_filename(""), "unnamed")
        self.assertEqual(safe_filename("   "), "unnamed")

    def test_safe_filename_length(self):
        """Test filename length limit"""
        long_name = "a" * 300
        result = safe_filename(long_name, max_length=100)
        self.assertLessEqual(len(result), 100)

    def test_format_chapter_title(self):
        """Test chapter title formatting"""
        self.assertEqual(format_chapter_title(1, "Start"), "第1章 Start")
        self.assertEqual(format_chapter_title(5), "第5章")

    def test_truncate_text(self):
        """Test text truncation"""
        long_text = "a" * 200
        result = truncate_text(long_text, max_length=50)
        self.assertLessEqual(len(result), 53)  # 50 + "..."

    def test_truncate_text_short(self):
        """Test truncation of short text"""
        short_text = "hello"
        result = truncate_text(short_text, max_length=50)
        self.assertEqual(result, "hello")


if __name__ == '__main__':
    unittest.main()
