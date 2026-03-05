# -*- coding: utf-8 -*-
"""重试机制"""

import asyncio
from typing import Callable, TypeVar, Optional
import logging

T = TypeVar('T')
logger = logging.getLogger(__name__)


async def async_retry(
    func: Callable[..., T],
    max_retries: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: tuple = (Exception,),
) -> Optional[T]:
    """
    异步重试装饰器

    Args:
        func: 要重试的异步函数
        max_retries: 最大重试次数
        delay: 初始延迟（秒）
        backoff: 退避系数
        exceptions: 需要重试的异常类型

    Returns:
        函数返回值，失败返回 None
    """
    current_delay = delay

    for attempt in range(max_retries):
        try:
            return await func()
        except exceptions as e:
            if attempt == max_retries - 1:
                logger.error(f"重试失败: {func.__name__} - {e}")
                raise

            logger.warning(f"重试 {attempt + 1}/{max_retries}: {func.__name__} - {e}")
            await asyncio.sleep(current_delay)
            current_delay *= backoff

    return None
