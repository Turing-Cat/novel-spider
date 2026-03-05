# -*- coding: utf-8 -*-
"""主程序入口"""

import asyncio
import logging
import sys

from cli import main as cli_main

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

if __name__ == '__main__':
    try:
        asyncio.run(cli_main())
    except KeyboardInterrupt:
        logging.info("程序中断")
        sys.exit(0)
    except Exception as e:
        logging.error(f"程序错误: {e}")
        sys.exit(1)
