# -*- coding: utf-8 -*-
"""数据库模型和操作"""

import sqlite3
import json
from pathlib import Path
from contextlib import contextmanager
from typing import List, Optional, Dict, Iterator
from dataclasses import dataclass, asdict
from datetime import datetime

from .schemas import (
    CREATE_BOOKS_SQL,
    CREATE_CHAPTERS_SQL,
    CREATE_CF_COOKIES_SQL,
    CREATE_INDEXES_SQL,
)


@dataclass
class Book:
    """书籍数据模型"""
    book_id: str
    title: str
    author: str = ""
    description: str = ""
    category: str = ""
    cover_url: str = ""
    status: str = "unknown"
    word_count: int = 0
    total_chapters: int = 0
    downloaded_chapters: int = 0
    source: str = "69shuba"
    created_at: str = ""
    updated_at: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> 'Book':
        return cls(**data)


@dataclass
class Chapter:
    """章节数据模型"""
    id: int = 0
    book_id: str = ""
    chapter_num: int = 0
    title: str = ""
    url: str = ""
    content: str = ""
    word_count: int = 0
    status: str = "pending"  # pending, downloading, completed, failed
    retry_count: int = 0
    downloaded_at: str = ""
    created_at: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def is_completed(self) -> bool:
        return self.status == 'completed'

    @property
    def can_retry(self) -> bool:
        return self.retry_count < 3


class Database:
    """数据库管理类"""

    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = Path(__file__).parent.parent / "data" / "novels.db"

        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """初始化数据库表"""
        with self.get_conn() as conn:
            # 启用外键约束
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")

            # 创建表
            conn.execute(CREATE_BOOKS_SQL)
            conn.execute(CREATE_CHAPTERS_SQL)
            conn.execute(CREATE_CF_COOKIES_SQL)

            # 创建索引
            for idx_sql in CREATE_INDEXES_SQL:
                conn.execute(idx_sql)

            conn.commit()

    @contextmanager
    def get_conn(self) -> Iterator[sqlite3.Connection]:
        """获取数据库连接（上下文管理器）"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ==================== 书籍操作 ====================

    def add_book(self, book: Book) -> bool:
        """添加书籍"""
        with self.get_conn() as conn:
            try:
                conn.execute("""
                    INSERT INTO books
                    (book_id, title, author, source, description, category, cover_url, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (book.book_id, book.title, book.author, book.source,
                      book.description, book.category, book.cover_url, book.status))
                return True
            except sqlite3.IntegrityError:
                return False

    def get_book(self, book_id: str) -> Optional[Book]:
        """获取书籍信息"""
        with self.get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM books WHERE book_id = ?", (book_id,)
            ).fetchone()
            return Book(**dict(row)) if row else None

    def list_books(self, source: str = None, limit: int = 100) -> List[Book]:
        """列出书籍"""
        with self.get_conn() as conn:
            if source:
                rows = conn.execute(
                    "SELECT * FROM books WHERE source = ? ORDER BY created_at DESC LIMIT ?",
                    (source, limit)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM books ORDER BY created_at DESC LIMIT ?",
                    (limit,)
                ).fetchall()
            return [Book(**dict(row)) for row in rows]

    def update_book_progress(self, book_id: str, downloaded: int, word_count: int):
        """更新书籍进度"""
        with self.get_conn() as conn:
            conn.execute("""
                UPDATE books
                SET downloaded_chapters = downloaded_chapters + ?,
                    word_count = word_count + ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE book_id = ?
            """, (downloaded, word_count, book_id))

    def get_book_stats(self, book_id: str) -> dict:
        """获取书籍统计信息"""
        with self.get_conn() as conn:
            row = conn.execute("""
                SELECT
                    b.*,
                    COUNT(c.id) as total_chapters,
                    SUM(CASE WHEN c.status = 'completed' THEN 1 ELSE 0 END) as completed
                FROM books b
                LEFT JOIN chapters c ON b.book_id = c.book_id
                WHERE b.book_id = ?
                GROUP BY b.book_id
            """, (book_id,)).fetchone()

            if row:
                return {
                    'total': row['total_chapters'] or 0,
                    'completed': row['completed'] or 0,
                    'pending': (row['total_chapters'] or 0) - (row['completed'] or 0),
                    'progress': round((row['completed'] or 0) / max(row['total_chapters'] or 1, 1) * 100, 2)
                }
            return {'total': 0, 'completed': 0, 'pending': 0, 'progress': 0}

    # ==================== 章节操作 ====================

    def add_chapters(self, book_id: str, chapters: List[Chapter]) -> int:
        """批量添加章节"""
        with self.get_conn() as conn:
            count = 0
            for ch in chapters:
                try:
                    conn.execute("""
                        INSERT INTO chapters (book_id, chapter_num, title, url)
                        VALUES (?, ?, ?, ?)
                    """, (book_id, ch.chapter_num, ch.title, ch.url))
                    count += 1
                except sqlite3.IntegrityError:
                    pass  # 章节已存在

            # 更新书籍总章节数
            conn.execute("""
                UPDATE books
                SET total_chapters = (SELECT COUNT(*) FROM chapters WHERE book_id = ?),
                    updated_at = CURRENT_TIMESTAMP
                WHERE book_id = ?
            """, (book_id, book_id))

            return count

    def get_pending_chapters(self, book_id: str, limit: int = 100) -> List[Chapter]:
        """获取待下载章节（支持断点续传）"""
        with self.get_conn() as conn:
            rows = conn.execute("""
                SELECT * FROM chapters
                WHERE book_id = ? AND status = 'pending'
                ORDER BY chapter_num
                LIMIT ?
            """, (book_id, limit)).fetchall()

            chapters = []
            for row in rows:
                ch = Chapter(**dict(row))
                chapters.append(ch)
            return chapters

    def get_chapter(self, book_id: str, chapter_num: int) -> Optional[Chapter]:
        """获取单个章节"""
        with self.get_conn() as conn:
            row = conn.execute("""
                SELECT * FROM chapters
                WHERE book_id = ? AND chapter_num = ?
            """, (book_id, chapter_num)).fetchone()

            return Chapter(**dict(row)) if row else None

    def update_chapter(self, chapter: Chapter) -> bool:
        """更新章节内容"""
        with self.get_conn() as conn:
            word_count = len(chapter.content) if chapter.content else 0
            cursor = conn.execute("""
                UPDATE chapters
                SET content = ?, word_count = ?, status = 'completed',
                    downloaded_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (chapter.content, word_count, chapter.id))

            if cursor.rowcount > 0:
                # 更新书籍进度
                conn.execute("""
                    UPDATE books
                    SET downloaded_chapters = downloaded_chapters + 1,
                        word_count = word_count + ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE book_id = ?
                """, (word_count, chapter.book_id))
                return True
            return False

    def mark_chapter_failed(self, chapter_id: int, retry_count: int) -> bool:
        """标记章节失败"""
        with self.get_conn() as conn:
            if retry_count >= 3:
                status = 'failed'
            else:
                status = 'pending'

            cursor = conn.execute("""
                UPDATE chapters
                SET status = ?, retry_count = ?
                WHERE id = ?
            """, (status, retry_count, chapter_id))

            return cursor.rowcount > 0

    def reset_failed_chapters(self, book_id: str) -> int:
        """重置失败章节，允许重新下载"""
        with self.get_conn() as conn:
            cursor = conn.execute("""
                UPDATE chapters
                SET status = 'pending', retry_count = 0
                WHERE book_id = ? AND status = 'failed'
            """, (book_id,))
            return cursor.rowcount

    def get_chapter_content(self, book_id: str, chapter_num: int) -> Optional[str]:
        """获取章节内容"""
        with self.get_conn() as conn:
            row = conn.execute("""
                SELECT content FROM chapters
                WHERE book_id = ? AND chapter_num = ? AND status = 'completed'
            """, (book_id, chapter_num)).fetchone()

            return row['content'] if row else None

    def export_book(self, book_id: str, output_path: str = None):
        """导出书籍为 TXT 文件"""
        book = self.get_book(book_id)
        if not book:
            raise ValueError(f"Book {book_id} not found")

        if output_path is None:
            output_path = f"{book.title}.txt"

        with self.get_conn() as conn:
            rows = conn.execute("""
                SELECT chapter_num, title, content
                FROM chapters
                WHERE book_id = ? AND status = 'completed'
                ORDER BY chapter_num
            """, (book_id,)).fetchall()

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(f"{book.title}\n")
            f.write(f"作者: {book.author}\n")
            f.write(f"{'='*50}\n\n")

            for row in rows:
                f.write(f"{row['title']}\n\n")
                f.write(f"{row['content']}\n\n")
                f.write(f"{'-'*30}\n\n")

    # ==================== Cookie 操作 ====================

    def save_site_cookie(self, site: str, cookie_jar: str, user_agent: str, expires_at: Optional[str]) -> int:
        """保存站点 Cookie（会使旧 active 记录失效）"""
        with self.get_conn() as conn:
            conn.execute(
                "UPDATE cf_cookies SET status = 'invalid' WHERE site = ? AND status = 'active'",
                (site,),
            )
            cursor = conn.execute(
                """
                INSERT INTO cf_cookies (site, cookie_jar, user_agent, expires_at, status)
                VALUES (?, ?, ?, ?, 'active')
                """,
                (site, cookie_jar, user_agent, expires_at),
            )
            return cursor.lastrowid

    def get_active_site_cookie(self, site: str) -> Optional[Dict]:
        """获取站点最新 active Cookie"""
        with self.get_conn() as conn:
            row = conn.execute(
                """
                SELECT *
                FROM cf_cookies
                WHERE site = ? AND status = 'active'
                ORDER BY id DESC
                LIMIT 1
                """,
                (site,),
            ).fetchone()
            return dict(row) if row else None

    def mark_site_cookie_invalid(self, site: str) -> int:
        """将站点 active Cookie 标记为 invalid"""
        with self.get_conn() as conn:
            cursor = conn.execute(
                """
                UPDATE cf_cookies
                SET status = 'invalid'
                WHERE site = ? AND status = 'active'
                """,
                (site,),
            )
            return cursor.rowcount

    def touch_site_cookie_verified_at(self, cookie_id: int) -> bool:
        """更新 Cookie 最近验证时间"""
        with self.get_conn() as conn:
            cursor = conn.execute(
                """
                UPDATE cf_cookies
                SET last_verified_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (cookie_id,),
            )
            return cursor.rowcount > 0
