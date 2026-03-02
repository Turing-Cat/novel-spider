"""
Unit tests for configuration module
"""
import os
import unittest
import tempfile
import yaml

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.config import Config


class TestConfig(unittest.TestCase):
    """Test configuration loading and access"""

    def setUp(self):
        """Set up test config file"""
        self.test_config = {
            'spider': {
                'delay': 2,
                'timeout': 20,
                'retry': 5,
                'concurrent': 2
            },
            'storage': {
                'format': ['txt', 'json'],
                'directory': './test_novels'
            },
            'log': {
                'level': 'DEBUG',
                'directory': './test_logs'
            }
        }

        # Create temporary config file
        self.temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False)
        yaml.dump(self.test_config, self.temp_file)
        self.temp_file.close()

    def tearDown(self):
        """Clean up test config file"""
        os.unlink(self.temp_file.name)

    def test_load_config(self):
        """Test configuration loading"""
        config = Config(self.temp_file.name)
        self.assertEqual(config.delay, 2)
        self.assertEqual(config.timeout, 20)
        self.assertEqual(config.retry, 5)

    def test_get_method(self):
        """Test get method with dot notation"""
        config = Config(self.temp_file.name)
        self.assertEqual(config.get('spider.delay'), 2)
        self.assertEqual(config.get('spider.nonexistent', 'default'), 'default')

    def test_storage_formats(self):
        """Test storage formats"""
        config = Config(self.temp_file.name)
        self.assertIn('txt', config.storage_formats)
        self.assertIn('json', config.storage_formats)


if __name__ == '__main__':
    unittest.main()
