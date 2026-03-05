# -*- coding: utf-8 -*-
"""数据库表结构定义"""

# 书籍表
CREATE_BOOKS_SQL = """
CREATE TABLE IF NOT EXISTS books (
    book_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT,
    source TEXT DEFAULT '69shuba',
    category TEXT,
    description TEXT,
    cover_url TEXT,
    status TEXT,
    word_count INTEGER DEFAULT 0,
    total_chapters INTEGER DEFAULT 0,
    downloaded_chapters INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

# 章节表
CREATE_CHAPTERS_SQL = """
CREATE TABLE IF NOT EXISTS chapters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id TEXT NOT NULL,
    chapter_num INTEGER NOT NULL,
    title TEXT NOT NULL,
    url TEXT UNIQUE,
    content TEXT,
    word_count INTEGER DEFAULT 0,
    status TEXT DEFAULT 'pending',
    retry_count INTEGER DEFAULT 0,
    downloaded_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(book_id, chapter_num),
    FOREIGN KEY (book_id) REFERENCES books(book_id)
);
"""

# Cloudflare Cookie 表
CREATE_CF_COOKIES_SQL = """
CREATE TABLE IF NOT EXISTS cf_cookies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site TEXT NOT NULL,
    cookie_jar TEXT NOT NULL,
    user_agent TEXT,
    acquired_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_verified_at TIMESTAMP,
    expires_at TIMESTAMP,
    status TEXT DEFAULT 'active'
);
"""

# 创建索引
CREATE_INDEXES_SQL = [
    "CREATE INDEX IF NOT EXISTS idx_chapters_book_num ON chapters(book_id, chapter_num);",
    "CREATE INDEX IF NOT EXISTS idx_chapters_status ON chapters(status);",
    "CREATE INDEX IF NOT EXISTS idx_books_source ON books(source);",
    "CREATE INDEX IF NOT EXISTS idx_cf_cookies_site_status ON cf_cookies(site, status);",
]
