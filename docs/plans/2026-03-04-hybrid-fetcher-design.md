# 混合内容获取方案（修订版，可落地）

**日期**: 2026-03-04  
**状态**: 设计修订，待分阶段实施

## 1. 设计目标

解决两个核心问题：
1. 章节正文当前大量依赖 Jina API，存在限流风险。
2. 现有下载吞吐较低，且没有把并发能力真正用起来。

同时满足一个硬约束：
1. 不能破坏当前 69shuba 的元数据和目录解析能力（目前依赖 Jina 返回的 Markdown 结构）。

## 2. 当前方案的关键修正

原方案需要以下调整，避免实施后回归：
1. **不重命名 `ContentFetcher`**。先保持接口和调用方稳定，避免一次性修改过多文件。
2. **按页面类型分流**，不是“所有请求都优先 aiohttp+cookie”。
3. **Cookie 存储改为完整 cookie jar**，不是只存 `cf_clearance`。
4. **刷新流程必须 single-flight**，同一站点同一时间仅允许一个刷新任务。
5. **性能目标分阶段设定**，先达成“章节直连成功率提升+Jina 占比下降”，再追求峰值吞吐。

## 3. 分流策略（按页面类型）

| 页面类型 | 首选 | 次选 | 兜底 |
|---|---|---|---|
| 书籍信息页 (`/book/{id}.htm`) | Jina | 直连 HTML | 失败返回错误 |
| 章节列表页 (`/book/{id}/`) | Jina | 直连 HTML（未来） | 失败返回错误 |
| 章节正文页 (`/txt/...`) | 直连 aiohttp(+cookie) | Trafilatura | Jina |

说明：
1. 信息页和目录页先继续走 Jina，确保兼容当前正则提取逻辑。
2. 性能优化重点放在“章节正文下载链路”，这是吞吐瓶颈。

## 4. 组件设计（v1）

### 4.1 HybridContentFetcher（新增）

职责：
1. 对外保持 `fetch_content(...)` 兼容签名。
2. 内部按 URL 类型路由到不同策略。
3. 章节正文优先走“直连+cookie”，失败再降级。

关键点：
1. 不替换现有 spider 的调用方式，减少改造面。
2. 对外仍可通过 `close()` 统一释放资源。

### 4.2 CookieStore（新增）

职责：
1. 站点级 cookie jar 的存取、失效标记、过期判断。
2. 保存与 cookie 匹配的 `user_agent`。
3. 保存 `last_verified_at`，通过真实请求结果更新可用性。

建议表结构（最小版）：
```sql
CREATE TABLE IF NOT EXISTS cf_cookies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site TEXT NOT NULL,
    cookie_jar TEXT NOT NULL,         -- JSON: [{"name":"...","value":"...","domain":"...","path":"..."}]
    user_agent TEXT,
    acquired_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_verified_at TIMESTAMP,
    expires_at TIMESTAMP,
    status TEXT DEFAULT 'active'      -- active / invalid
);

CREATE INDEX IF NOT EXISTS idx_cf_cookies_site_status
ON cf_cookies(site, status);
```

### 4.3 PlaywrightClient（新增）

职责：
1. 仅在 cookie 不可用或连续 403 时触发。
2. 获取整套 cookies + UA，而不是单个字段。

约束：
1. 单站点 single-flight：重复触发只等待同一个刷新任务。
2. 失败不阻塞下载主流程，主流程继续走 Jina 兜底。

## 5. 并发与状态机

站点状态：
1. `normal`: 优先直连章节。
2. `degraded`: 直连失败率高，暂时优先 Jina，同时后台刷新 cookie。
3. `recovering`: 刷新成功后小流量探测直连，成功后回 `normal`。

触发规则（建议）：
1. 连续 `N=3` 次章节 403 -> `degraded`。
2. 刷新成功后，先探测 `M=5` 章，成功率 >= 80% 再切回 `normal`。
3. 刷新失败则保持 `degraded`，并执行指数退避（例如 1m/2m/5m）。

## 6. 实施拆分（每次最多 3 个文件）

### 迭代 A：接入骨架，不改解析行为
目标：引入可替换 fetcher，但默认行为不变。

文件：
1. `core/hybrid_fetcher.py`（新增，先复用现有 `ContentFetcher` 行为）
2. `cli.py`（把实例化改为 `HybridContentFetcher`）
3. `core/__init__.py`（导出新类）

验收：
1. `add`、`download`、`export` 命令行为与当前一致。
2. 不出现新增解析回归。

### 迭代 B：Cookie 持久化 + 降级控制
目标：加入 cookie 数据面和状态切换，不引入 Playwright。

文件：
1. `models/schemas.py`（新增 `cf_cookies` 表）
2. `models/database.py`（新增 cookie CRUD）
3. `core/cookie_manager.py`（新增管理逻辑）

验收：
1. 能写入/读取 cookie jar。
2. 能在 403 后标记 invalid 并切换 degraded。

### 迭代 C：Playwright 刷新链路
目标：打通自动刷新，不阻塞主下载。

文件：
1. `core/playwright_client.py`（新增）
2. `core/hybrid_fetcher.py`（接入 single-flight 刷新）
3. `requirements.txt`（新增 `playwright`）

验收：
1. cookie 失效时自动触发刷新任务。
2. 刷新期间章节下载可继续（Jina 兜底）。

### 迭代 D：吞吐优化（可选）
目标：提升下载速度，逐步接入并发下载器。

文件（建议先小步）：
1. `cli.py`（拆出章节下载执行器接口）
2. `core/scheduler.py`（补齐真实下载实现）
3. `config/settings.py`（并发参数可配置）

验收：
1. 在同一本书上吞吐高于当前基线。
2. 不出现数据库锁冲突导致的大面积失败。

## 7. 测试与观测

最小可执行测试集：
1. 目录解析回归测试：`add` 后章节数与当前版本一致。
2. 章节下载正确性：随机抽样章节正文非空且通过现有验证。
3. 403 降级测试：模拟直连 403，确认自动切换 Jina。
4. 刷新并发测试：并发触发刷新时仅创建一个 Playwright 任务。
5. 断点续传测试：中断后再次 `download` 可继续。

建议新增指标：
1. `chapter_fetch_direct_success_rate`
2. `chapter_fetch_jina_ratio`
3. `cookie_refresh_count` / `cookie_refresh_fail_count`
4. `download_chapters_per_min`

## 8. 目标值（分阶段）

| 指标 | 现状估计 | 阶段目标 |
|---|---|---|
| 章节直连成功率 | 低 | >=60%（先达标） |
| Jina 依赖比例（章节） | 高 | <=40%（阶段 C） |
| 下载速度 | ~5 章/分钟 | 10-15 章/分钟（阶段 D） |
| 可用性 | 有单点风险 | 403 自动降级可持续下载 |

说明：`20-30 章/分钟` 作为长期目标，需在并发下载器真正接入后再评估。

## 9. 风险与回滚

主要风险：
1. Cloudflare 校验策略变化，导致 cookie 可用期极短。
2. Playwright 在 Docker/CI 缺系统依赖。
3. 并发写库导致锁竞争。

应对：
1. 保留 Jina 兜底且可通过配置强制全量 Jina 模式。
2. 为 Docker 单独提供 Playwright 运行镜像或依赖安装步骤。
3. 并发优化阶段优先控制批次大小，并监控 `database is locked` 错误率。

## 10. 非目标（当前阶段不做）

1. 不在本轮改造多站点通用反爬框架。
2. 不在本轮引入代理池自动轮换。
3. 不在本轮替换 SQLite。
