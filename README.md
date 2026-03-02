# Novel Spider

A production-ready Python novel spider with configuration management, retry mechanisms, progress tracking, and multi-format storage.

## Features

- 🚀 **Retry Mechanism**: Automatic retry with exponential backoff
- 📝 **Multi-format Storage**: Save novels as TXT or JSON
- 📊 **Progress Tracking**: Resume from interruption
- 🛡️ **Random User-Agent**: Rotate user agents to avoid blocking
- ⚙️ **Configurable**: YAML-based configuration
- 📋 **Logging**: Daily rotating logs with multiple levels
- 🔌 **Extensible**: Easy to add new website parsers

## Installation

```bash
# Clone repository
git clone https://github.com/Turing-Cat/novel-spider.git
cd novel-spider

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Usage

```python
from src.main import NovelSpiderApp
from src.parsers import ExampleParser

# Create spider instance
app = NovelSpiderApp()

# Add a parser for your target website
parser = ExampleParser("https://example.com/novel/12345")
app.add_parser(parser)

# Start crawling
app.run()
```

## Configuration

Edit `config.yaml` to customize:

```yaml
spider:
  delay: 1              # Request interval (seconds)
  timeout: 30           # Request timeout
  retry: 3              # Retry attempts
  concurrent: 1         # Concurrent requests

storage:
  format: ['txt', 'json']
  directory: ./novels
```

## Project Structure

```
novel-spider/
├── README.md
├── requirements.txt
├── config.yaml
├── src/
│   ├── __init__.py
│   ├── main.py         # Application entry point
│   ├── config.py       # Configuration loader
│   ├── spider.py       # Spider base class
│   ├── parsers.py      # Website parsers
│   ├── storage.py      # File storage
│   ├── logger.py       # Logging module
│   └── utils.py        # Utility functions
├── logs/
├── novels/
└── tests/
```

## Adding New Parsers

1. Inherit from `BaseParser` in `parsers.py`
2. Implement required methods:
   - `get_novel_info()` - Get title, author, description
   - `get_chapter_list()` - Get list of chapters
   - `get_chapter_content()` - Get chapter content

Example:

```python
from src.parsers import BaseParser
from bs4 import BeautifulSoup

class MyParser(BaseParser):
    def get_novel_info(self):
        soup = BeautifulSoup(self.fetch(self.url), 'html.parser')
        return {
            'title': soup.select_one('h1').text,
            'author': soup.select_one('.author').text,
        }

    def get_chapter_list(self):
        # Implementation
        pass

    def get_chapter_content(self, chapter_url):
        # Implementation
        pass
```

## License

MIT License

## Disclaimer

This tool is for personal use only. Please respect the terms of service of the target websites and copyright laws.
