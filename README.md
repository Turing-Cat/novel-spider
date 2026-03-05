# Novel Spider Pro

生产级小说爬虫，支持断点续传和多层解析策略。

## 特性

- **SQLite 存储**: 统一管理书籍、章节和进度
- **断点续传**: 中断后可直接继续，不重复下载
- **三层解析**: 定制规则 → Trafilatura → Jina API
- **并发控制**: 智能请求限流
- **多站点**: 易于扩展新网站支持

## 安装

```bash
pip install -r requirements.txt
```

## 使用

### 添加书籍

```bash
python main.py add 55738
```

### 下载书籍

```bash
python main.py download 55738
```

支持断点续传，中断后重新运行相同命令即可继续。

### 导出书籍

```bash
python main.py export 55738 -o 输出文件.txt
```

### 查看列表

```bash
python main.py list
```

### 查看详情

```bash
python main.py show 55738
```

## 项目结构

```
novel-spider-pro/
├── config/          # 配置文件
├── core/            # 核心组件
├── sites/           # 站点实现
├── models/          # 数据模型
├── utils/           # 工具函数
├── cli.py           # 命令行接口
├── main.py          # 主入口
└── data/            # 数据目录 (SQLite)
```

## 三层解析策略

1. **定制规则**: 使用 CSS 选择器快速提取
2. **Trafilatura**: 智能识别正文内容
3. **Jina API**: 兜底方案，处理复杂页面

## Docker

```bash
docker build -t novel-spider-pro .
docker run -v $(pwd)/data:/app/data novel-spider-pro
```

## 许可

仅供学习交流使用。
