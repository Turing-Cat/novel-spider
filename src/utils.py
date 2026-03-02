"""
Utility functions for novel spider
"""
import time
import random
import chardet
from typing import Optional, List
from functools import wraps
import logging


def random_user_agent(user_agents: List[str]) -> str:
    """
    Get a random user agent from list

    Args:
        user_agents: List of user agent strings

    Returns:
        Random user agent string
    """
    return random.choice(user_agents) if user_agents else ""


def detect_encoding(content: bytes) -> str:
    """
    Detect encoding of content

    Args:
        content: Raw bytes content

    Returns:
        Detected encoding (defaults to utf-8)
    """
    result = chardet.detect(content)
    encoding = result.get('encoding', 'utf-8')

    # Common encoding corrections
    if encoding:
        encoding = encoding.lower()
        if encoding in ['gb2312', 'gbk']:
            encoding = 'gbk'
        elif encoding.startswith('utf'):
            encoding = 'utf-8'

    return encoding or 'utf-8'


def safe_filename(filename: str, max_length: int = 200) -> str:
    """
    Convert string to safe filename

    Args:
        filename: Original filename
        max_length: Maximum filename length

    Returns:
        Safe filename string
    """
    # Remove or replace invalid characters
    invalid_chars = ['<', '>', ':', '"', '/', '\\', '|', '?', '*']
    safe_name = filename

    for char in invalid_chars:
        safe_name = safe_name.replace(char, '_')

    # Remove control characters
    safe_name = ''.join(char for char in safe_name if ord(char) >= 32)

    # Trim whitespace
    safe_name = safe_name.strip()

    # Limit length
    if len(safe_name) > max_length:
        safe_name = safe_name[:max_length]

    return safe_name or 'unnamed'


def format_chapter_title(index: int, title: Optional[str] = None) -> str:
    """
    Format chapter title with index

    Args:
        index: Chapter index (1-based)
        title: Chapter title

    Returns:
        Formatted chapter title
    """
    if title:
        return f"第{index}章 {title}"
    return f"第{index}章"


def sleep_with_jitter(base_delay: float, jitter: float = 0.5) -> None:
    """
    Sleep for base_delay plus random jitter

    Args:
        base_delay: Base delay in seconds
        jitter: Maximum random jitter in seconds
    """
    actual_delay = base_delay + random.uniform(0, jitter)
    time.sleep(actual_delay)


def retry_on_failure(
    max_retries: int = 3,
    base_delay: float = 1.0,
    exceptions: tuple = (Exception,),
    logger: Optional[logging.Logger] = None
):
    """
    Decorator for retrying functions on failure

    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Base delay between retries
        exceptions: Tuple of exceptions to catch
        logger: Logger for logging retry attempts

    Returns:
        Decorator function
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e

                    if attempt < max_retries:
                        delay = base_delay * (2 ** attempt) + random.uniform(0, 1)
                        if logger:
                            logger.warning(
                                f"Attempt {attempt + 1} failed: {e}. "
                                f"Retrying in {delay:.2f}s..."
                            )
                        time.sleep(delay)
                    else:
                        if logger:
                            logger.error(
                                f"All {max_retries + 1} attempts failed. "
                                f"Final error: {e}"
                            )

            raise last_exception

        return wrapper
    return decorator


def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """
    Truncate text to maximum length

    Args:
        text: Original text
        max_length: Maximum length
        suffix: Suffix to add if truncated

    Returns:
        Truncated text
    """
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def merge_text_files(input_files: List[str], output_file: str) -> None:
    """
    Merge multiple text files into one

    Args:
        input_files: List of input file paths
        output_file: Output file path
    """
    with open(output_file, 'w', encoding='utf-8') as outf:
        for input_file in input_files:
            try:
                with open(input_file, 'r', encoding='utf-8') as inf:
                    outf.write(inf.read())
                    outf.write('\n\n')
            except Exception as e:
                logging.warning(f"Failed to merge {input_file}: {e}")


def calculate_eta(start_time: float, completed: int, total: int) -> str:
    """
    Calculate estimated time to completion

    Args:
        start_time: Start time timestamp
        completed: Number of completed items
        total: Total number of items

    Returns:
        Formatted ETA string
    """
    if completed == 0:
        return "Unknown"

    elapsed = time.time() - start_time
    rate = completed / elapsed

    if rate == 0:
        return "Unknown"

    remaining = total - completed
    eta_seconds = remaining / rate

    hours = int(eta_seconds // 3600)
    minutes = int((eta_seconds % 3600) // 60)
    seconds = int(eta_seconds % 60)

    if hours > 0:
        return f"{hours}h {minutes}m {seconds}s"
    elif minutes > 0:
        return f"{minutes}m {seconds}s"
    else:
        return f"{seconds}s"
