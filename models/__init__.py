# -*- coding: utf-8 -*-
"""数据模型"""

from .database import Book, Chapter, Database
from .schemas import CREATE_BOOKS_SQL, CREATE_CHAPTERS_SQL

__all__ = ['Book', 'Chapter', 'Database', 'CREATE_BOOKS_SQL', 'CREATE_CHAPTERS_SQL']
