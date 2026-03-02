"""
Logging module with daily rotation and multiple handlers
"""
import os
import logging
from logging.handlers import TimedRotatingFileHandler
from datetime import datetime
from typing import Optional


def setup_logger(
    name: str = 'novel_spider',
    log_dir: str = None,
    log_level: str = 'INFO',
    console: bool = True
) -> logging.Logger:
    """
    Setup logger with file and console handlers

    Args:
        name: Logger name
        log_dir: Directory for log files
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
        console: Whether to add console handler

    Returns:
        Configured logger instance
    """
    # Create logger
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # Clear existing handlers
    logger.handlers.clear()

    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # File handler with daily rotation
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, f'{name}.log')

        file_handler = TimedRotatingFileHandler(
            log_file,
            when='midnight',
            interval=1,
            backupCount=30,
            encoding='utf-8'
        )
        file_handler.suffix = '%Y-%m-%d'
        file_handler.setFormatter(formatter)
        file_handler.setLevel(getattr(logging, log_level.upper(), logging.INFO))
        logger.addHandler(file_handler)

    # Console handler
    if console:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.setLevel(getattr(logging, log_level.upper(), logging.INFO))
        logger.addHandler(console_handler)

    return logger


class NovelSpiderLogger:
    """Wrapper class for convenient logging"""

    def __init__(self, name: str = 'novel_spider', config=None):
        """
        Initialize logger

        Args:
            name: Logger name
            config: Config object with logging settings
        """
        if config:
            self.logger = setup_logger(
                name=name,
                log_dir=config.log_dir,
                log_level=config.log_level,
                console=config.log_console
            )
        else:
            self.logger = setup_logger(name=name)

    def debug(self, message: str) -> None:
        """Log debug message"""
        self.logger.debug(message)

    def info(self, message: str) -> None:
        """Log info message"""
        self.logger.info(message)

    def warning(self, message: str) -> None:
        """Log warning message"""
        self.logger.warning(message)

    def error(self, message: str, exc_info: bool = False) -> None:
        """Log error message

        Args:
            message: Error message
            exc_info: Whether to include exception traceback
        """
        self.logger.error(message, exc_info=exc_info)

    def critical(self, message: str, exc_info: bool = False) -> None:
        """Log critical message

        Args:
            message: Critical message
            exc_info: Whether to include exception traceback
        """
        self.logger.critical(message, exc_info=exc_info)

    def log_progress(self, current: int, total: int, message: str = "") -> None:
        """
        Log progress with percentage

        Args:
            current: Current progress value
            total: Total value
            message: Additional message
        """
        if total > 0:
            percentage = (current / total) * 100
            self.info(f"Progress: {current}/{total} ({percentage:.1f}%) {message}")
        else:
            self.info(f"Progress: {current} {message}")

    def __repr__(self) -> str:
        return f"NovelSpiderLogger(name='{self.logger.name}')"
