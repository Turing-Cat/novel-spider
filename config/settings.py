# -*- coding: utf-8 -*-
"""配置文件"""

from pathlib import Path

# 项目根目录
BASE_DIR = Path(__file__).parent.parent

# 数据库配置
DATABASE_PATH = BASE_DIR / "data" / "novels.db"

# 并发配置
MAX_CONCURRENT_REQUESTS = 5
REQUEST_DELAY = 1.0  # 秒

# 请求超时
REQUEST_TIMEOUT = 30

# 重试配置
MAX_RETRY = 3
RETRY_DELAY = 2.0

# Jina API 配置
JINA_API_URL = "https://r.jina.ai/{}"

# 混合抓取开关（紧急回滚）
FORCE_JINA = False

# Cloudflare 降级/恢复参数
CF_DEGRADE_THRESHOLD = 3
CF_RECOVERY_PROBE_SIZE = 5
CF_RECOVERY_SUCCESS_RATE = 0.8

# User-Agent 池
UA_POOL = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
]

# 网站配置
SITES_CONFIG = {
    "69shuba": {
        "name": "69书吧",
        "base_url": "https://www.69shuba.com",
        "book_url_template": "https://www.69shuba.com/book/{book_id}.htm",
        "chapter_url_template": "https://www.69shuba.com/txt/{book_id}/{chapter_id}",
        "enabled": True,
    }
}

# 日志配置
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

# 内容验证
MIN_CONTENT_LENGTH = 50
MAX_CONTENT_LENGTH = 50000
