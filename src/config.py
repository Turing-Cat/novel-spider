"""
Configuration management module
Loads and validates configuration from YAML file
"""
import os
import yaml
from typing import Any, Dict, List, Optional


class Config:
    """Configuration manager for novel spider"""

    def __init__(self, config_path: str = None):
        """
        Initialize configuration

        Args:
            config_path: Path to config.yaml file
        """
        if config_path is None:
            # Default to config.yaml in project root
            self.root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            config_path = os.path.join(self.root_dir, 'config.yaml')

        self.config_path = config_path
        self._config: Dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        """Load configuration from YAML file"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f) or {}
        except FileNotFoundError:
            raise FileNotFoundError(f"Configuration file not found: {self.config_path}")
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML format: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value by dot-notation key

        Args:
            key: Configuration key (e.g., 'spider.delay')
            default: Default value if key not found

        Returns:
            Configuration value or default
        """
        keys = key.split('.')
        value = self._config

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default

        return value

    @property
    def spider(self) -> Dict[str, Any]:
        """Get spider configuration"""
        return self._config.get('spider', {})

    @property
    def storage(self) -> Dict[str, Any]:
        """Get storage configuration"""
        return self._config.get('storage', {})

    @property
    def log(self) -> Dict[str, Any]:
        """Get logging configuration"""
        return self._config.get('log', {})

    @property
    def user_agents(self) -> List[str]:
        """Get list of user agents for rotation"""
        return self._config.get('user_agents', [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        ])

    @property
    def proxy(self) -> Optional[Dict[str, str]]:
        """Get proxy configuration"""
        return self._config.get('proxy')

    # Convenience properties
    @property
    def delay(self) -> float:
        """Request delay in seconds"""
        return float(self.spider.get('delay', 1))

    @property
    def timeout(self) -> int:
        """Request timeout in seconds"""
        return int(self.spider.get('timeout', 30))

    @property
    def retry(self) -> int:
        """Number of retry attempts"""
        return int(self.spider.get('retry', 3))

    @property
    def concurrent(self) -> int:
        """Number of concurrent requests"""
        return int(self.spider.get('concurrent', 1))

    @property
    def max_chapters(self) -> Optional[int]:
        """Maximum chapters to download (None for unlimited)"""
        max_ch = self.spider.get('max_chapters')
        return int(max_ch) if max_ch else None

    @property
    def storage_formats(self) -> List[str]:
        """Storage formats (txt, json)"""
        formats = self.storage.get('format', ['txt'])
        return formats if isinstance(formats, list) else [formats]

    @property
    def novels_dir(self) -> str:
        """Novels storage directory"""
        directory = self.storage.get('directory', './novels')
        return os.path.join(self.root_dir, directory)

    @property
    def progress_dir(self) -> str:
        """Progress files directory"""
        directory = self.storage.get('progress_dir', './progress')
        return os.path.join(self.root_dir, directory)

    @property
    def merge_txt(self) -> bool:
        """Whether to merge chapters into single TXT file"""
        return bool(self.storage.get('merge_txt', True))

    @property
    def log_level(self) -> str:
        """Log level"""
        return self.log.get('level', 'INFO')

    @property
    def log_dir(self) -> str:
        """Log directory"""
        directory = self.log.get('directory', './logs')
        return os.path.join(self.root_dir, directory)

    @property
    def log_console(self) -> bool:
        """Whether to log to console"""
        return bool(self.log.get('console', True))

    def ensure_directories(self) -> None:
        """Create necessary directories if they don't exist"""
        directories = [self.novels_dir, self.progress_dir, self.log_dir]
        for directory in directories:
            os.makedirs(directory, exist_ok=True)

    def __repr__(self) -> str:
        return f"Config(config_path='{self.config_path}')"
