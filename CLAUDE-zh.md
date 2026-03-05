# CLAUDE-zh.md

本文件为 Claude Code (claude.ai/code) 提供在此代码库中工作的指导。

## 开发命令

### 运行爬虫
```bash
# 添加书籍（解析元数据和章节列表）
python main.py add <book_id>

# 下载章节（支持断点续传 - 中断后自动继续）
python main.py download <book_id>

# 下载指定数量章节
python main.py download <book_id> --limit 10

# 导出已下载书籍为 TXT
python main.py export <book_id> -o output.txt

# 列出所有书籍
python main.py list

# 显示书籍详情和进度
python main.py show <book_id>
```

### 依赖安装
```bash
pip install -r requirements.txt
```

### 数据库位置
- SQLite 数据库: `data/novels.db`
- 首次运行时自动创建

## 架构概览

### 三层内容获取策略

本爬虫的核心是 `ContentFetcher` 类 (`core/fetcher.py`)，实现了回退策略：

1. **定制规则** (`_fetch_with_custom_rules`): 直接 HTTP + CSS 选择器 - 最快但会被 Cloudflare 拦截
2. **Trafilatura** (`_fetch_with_trafilatura`): 智能内容提取 - 能处理多数网站但 403 时失败
3. **Jina API** (`_fetch_with_jina`): `https://r.jina.ai/{url}` - 可靠的兜底方案，返回 Markdown

**重要注意**: 添加站点支持时，需根据场景使用正确参数调用 `fetch_content()`：
- 信息/章节列表页: `skip_validation=True, clean_links=False` (保留 Markdown 链接)
- 章节内容: `clean_links=True` (移除导航噪音)

**切勿**为 Jina API 请求添加自定义 User-Agent 头 - 会返回 403。

### 爬虫注册模式

站点通过 `sites/base.py` 中的装饰器注册：

```python
@register_spider('sitename')
class SiteSpider(BaseSiteSpider):
    SITE_NAME = "sitename"
    BASE_URL = "https://example.com"
```

注册在 `sites/base.py` 导入爬虫模块时触发。实现新爬虫后，在 `sites/base.py` 底部添加导入：

```python
from .site_newsite import NewSiteSpider
```

### 数据流

1. **CLI** (`cli.py`) - 入口点，创建 `ContentFetcher` 和 `Database`
2. **爬虫工厂** (`sites/base.py`) - 返回站点特定的爬虫实例
3. **BaseSiteSpider** (`core/spider.py`) - 抽象基类，定义契约方法
4. **Database** (`models/database.py`) - SQLite CRUD，支持进度跟踪

### 数据库表结构

- **books**: 元数据（标题、作者、进度统计）
- **chapters**: 单个章节及其内容，状态（pending/completed/failed）
- **断点续传能力**: 自动查询 `status='pending'` 的章节

### 69书吧特定说明

示例实现 (`sites/site_69shuba.py`) 展示了：
- Jina API 为书籍信息和章节列表返回 Markdown 格式
- 章节标题匹配模式：`^第[\d\w]+[章回节卷篇]` 或 `^序[章节言]` 或 `^楔子`
- 从 Jina 格式提取标题：`^Title:\s*(.+?)$` 使用 MULTI_LINE 标志
- 章节列表格式：`* [第1章 标题](https://www.69shuba.com/txt/55738/123456)`

## 添加新站点支持

1. 创建 `sites/site_{sitename}.py` 继承 `BaseSiteSpider`
2. 实现必需方法：`parse_novel_info()`、`parse_chapter_list()`、`download_chapter()`
3. 添加 `@register_spider('sitename')` 装饰器
4. 在 `sites/base.py` 中导入
5. 如需要，更新 `config/settings.py` 中的 SITES_CONFIG

## 关键实现细节

- **WAL 模式已启用** 以优化 SQLite 并发访问
- **外键约束已启用** 保证数据完整性
- **重试次数跟踪**: 章节失败 3 次后永久失败 (status='failed')
- **进度跟踪更新**: `downloaded_chapters` 和 `word_count` 与内容原子性更新
