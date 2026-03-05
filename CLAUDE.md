# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Commands

### Running the Spider
```bash
# Add a book (parses metadata and chapter list)
python main.py add <book_id>

# Download chapters (supports resume - interrupted downloads continue automatically)
python main.py download <book_id>

# Download limited chapters
python main.py download <book_id> --limit 10

# Export downloaded book to TXT
python main.py export <book_id> -o output.txt

# List all books
python main.py list

# Show book details and progress
python main.py show <book_id>
```

### Dependencies
```bash
pip install -r requirements.txt
```

### Database Location
- SQLite database: `data/novels.db`
- Automatically created on first run

## Architecture Overview

### Three-Layer Content Fetching Strategy

The core of this spider is the `ContentFetcher` class (`core/fetcher.py`) which implements a fallback strategy:

1. **Custom Rules** (`_fetch_with_custom_rules`): Direct HTTP with CSS selectors - fastest but blocked by Cloudflare
2. **Trafilatura** (`_fetch_with_trafilatura`): Smart content extraction - handles many sites but fails on 403
3. **Jina API** (`_fetch_with_jina`): `https://r.jina.ai/{url}` - reliable fallback that returns Markdown

**Important**: When adding site support, call `fetch_content()` with appropriate parameters:
- For info/chapter list pages: `skip_validation=True, clean_links=False` (preserves Markdown links)
- For chapter content: `clean_links=True` (removes navigation noise)

**DO NOT** add custom User-Agent headers for Jina API requests - it will return 403.

### Spider Registration Pattern

Sites are registered via decorator in `sites/base.py`:

```python
@register_spider('sitename')
class SiteSpider(BaseSiteSpider):
    SITE_NAME = "sitename"
    BASE_URL = "https://example.com"
```

The registration happens when `sites/base.py` imports the spider module. After implementing a new spider, add the import at the bottom of `sites/base.py`:

```python
from .site_newsite import NewSiteSpider
```

### Data Flow

1. **CLI** (`cli.py`) - Entry point, creates `ContentFetcher` and `Database`
2. **Spider Factory** (`sites/base.py`) - Returns site-specific spider instance
3. **BaseSiteSpider** (`core/spider.py`) - Abstract base with contract methods
4. **Database** (`models/database.py`) - SQLite CRUD with progress tracking

### Database Schema

- **books**: Metadata (title, author, progress stats)
- **chapters**: Individual chapters with content, status (pending/completed/failed)
- **Resume capability**: Queries chapters where `status='pending'` automatically

### 69书吧 Specific Notes

The example implementation (`sites/site_69shuba.py`) shows:
- Jina API returns Markdown format for book info and chapter lists
- Chapter titles match pattern: `^第[\d\w]+[章回节卷篇]` or `^序[章节言]` or `^楔子`
- Title extraction from Jina format: `^Title:\s*(.+?)$` with MULTI_LINE flag
- Chapter list format: `* [第1章 标题](https://www.69shuba.com/txt/55738/123456)`

## Adding New Site Support

1. Create `sites/site_{sitename}.py` extending `BaseSiteSpider`
2. Implement required methods: `parse_novel_info()`, `parse_chapter_list()`, `download_chapter()`
3. Add `@register_spider('sitename')` decorator
4. Import in `sites/base.py`
5. Update `config/settings.py` SITES_CONFIG if needed

## Key Implementation Details

- **WAL mode enabled** on SQLite for better concurrent access
- **Foreign keys enabled** for data integrity
- **Retry count tracking**: Chapters fail permanently after 3 retries (status='failed')
- **Progress tracking**: `downloaded_chapters` and `word_count` updated atomically with content


## 要求
1、写代码之前，先说清楚你打算怎么做，等我确认了再动手。

2、如果我给的需求不够明确，先问清楚再写代码，别自己猜。

3、每次写完代码之后，把你能想到的边界情况列出来，再建议几个测试用例覆盖它们。

4、如果一个任务需要改三个以上的文件，先停下来，把它拆成更小的任务再做。

5、遇到 bug 的时候，先写一个能复现这个 bug 的测试，然后修到测试通过为止。

6、每次我纠正你的时候，想想自己哪里做错了，拿出一个方案确保以后不再犯同样的错。