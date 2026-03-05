# 本地混合小说下载方案设计（69shuba）

**日期**: 2026-03-04  
**状态**: 已评审（用户确认）

## 1. 目标与约束

### 目标
1. 优先提升稳定性，保证整本书可持续下载。
2. 同时提升下载速度，减少对 Jina 的强依赖。
3. 方案尽量免费，在本地可长期运行。

### 约束
1. 运行环境：本地个人电脑常驻运行。
2. 可接受偶尔手动打开浏览器通过 Cloudflare 验证。
3. 当前站点：`https://www.69shuba.com/book/55738.htm`（后续可扩展）。
4. 不破坏现有 `add/download/export` CLI 体验。

## 2. 总体架构

保留当前业务骨架：`CLI -> Spider -> Database`，新增抓取内核层：

1. `HybridContentFetcher`
2. `CookieManager`
3. `PlaywrightClient`

页面分流策略：
1. 书籍信息页（`/book/{id}.htm`）：优先 Jina（兼容现有解析）。
2. 章节目录页（`/book/{id}/`）：优先 Jina（兼容现有解析）。
3. 章节正文页（`/txt/...`）：优先直连 `aiohttp + cookie`，失败降级 `Trafilatura`，最后 Jina 兜底。

## 3. 关键组件设计

### 3.1 HybridContentFetcher

职责：
1. 维持 `fetch_content(...)` 兼容接口。
2. 基于 URL 或 `page_type` 做策略路由。
3. 管理站点状态机（`normal / degraded / recovering`）。

建议接口：
```python
async def fetch_content(
    url: str,
    page_type: str,
    custom_selector: str | None = None,
    skip_validation: bool = False,
    clean_links: bool = False
) -> str | None
```

### 3.2 CookieManager

职责：
1. 管理站点 cookie jar 的存储、读取、失效标记。
2. 维护 cookie 对应的 user-agent。
3. 记录最近验证时间和状态。

建议表结构（新增）：
```sql
CREATE TABLE IF NOT EXISTS cf_cookies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site TEXT NOT NULL,
    cookie_jar TEXT NOT NULL,  -- JSON array of cookies
    user_agent TEXT,
    acquired_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_verified_at TIMESTAMP,
    expires_at TIMESTAMP,
    status TEXT DEFAULT 'active' -- active / invalid
);
```

### 3.3 PlaywrightClient

职责：
1. cookie 无效或连续 403 时刷新凭证。
2. 获取整套 cookie + UA，而不只 `cf_clearance`。

控制要求：
1. 单站点 single-flight：同一时刻只允许一个刷新任务。
2. 刷新失败不阻塞下载主流程。

## 4. 数据流

### 4.1 添加书籍（`add`）
1. 信息页通过 Jina 获取并解析元数据。
2. 目录页通过 Jina 获取并解析章节列表。
3. 写入 `books` 与 `chapters`。

### 4.2 下载书籍（`download`）
1. 章节正文先尝试 `aiohttp+cookie`。
2. 失败后尝试 `Trafilatura`，再失败走 Jina。
3. 成功写入正文并更新进度；失败累计重试计数。

## 5. 容错与状态机

状态定义：
1. `normal`：优先直连正文。
2. `degraded`：直连失败率高，优先 Jina，同时后台刷新 cookie。
3. `recovering`：刷新成功后小流量探测，成功后回到 `normal`。

建议阈值：
1. 连续 3 次正文 403 -> `degraded`。
2. 刷新成功后探测 5 章，成功率 >= 80% -> `normal`。
3. 刷新失败使用指数退避重试，不阻塞当前下载任务。

## 6. 并发与性能策略

1. 本地默认并发从 5 起步，可调到 8-12。
2. 章节下载分批执行，每批统计直连成功率和降级比例。
3. 保留断点续传与失败重试，避免因短时封禁导致整本中断。

## 7. 观测指标

1. `chapter_fetch_direct_success_rate`
2. `chapter_fetch_jina_ratio`
3. `cookie_refresh_success_count`
4. `cookie_refresh_fail_count`
5. `download_chapters_per_min`

阶段目标：
1. Jina 占比（章节）降到 <= 40%。
2. 速度从约 5 章/分钟提升到 10-15 章/分钟。
3. 连续 403 时仍可持续下载（自动降级）。

## 8. 测试策略

1. 回归测试：`add 55738` 后章节数与现状一致。
2. 正文正确性：随机抽样章节正文非空且通过现有校验。
3. 降级测试：模拟直连 403，确认自动切到 Jina。
4. 刷新互斥测试：并发触发刷新仅出现一个 Playwright 任务。
5. 断点续传测试：中断后再次运行 `download` 可继续。

## 9. 迁移与回滚

迁移原则：
1. 先引入兼容新 fetcher，不立即替换业务结构。
2. 分阶段切换章节正文下载策略。

回滚策略：
1. 提供配置项 `FORCE_JINA=true`，可一键退回全 Jina 模式。
2. 主业务表（`books/chapters`）不做破坏性变更。

## 10. 非目标

1. 本轮不引入付费代理方案。
2. 本轮不替换 SQLite。
3. 本轮不重构多站点通用反爬框架。
