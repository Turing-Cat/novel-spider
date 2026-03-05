# Local Hybrid Downloader Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a local-first hybrid downloader for 69shuba that improves stability and speed by prioritizing direct chapter fetch with cookie refresh and Jina fallback.

**Architecture:** Keep the current CLI/Spider/DB structure. Introduce a `HybridContentFetcher` that routes by page type, add cookie persistence + refresh orchestration, and keep Jina as guaranteed fallback. Roll out in small TDD increments to avoid regressions in existing add/download/export behavior.

**Tech Stack:** Python 3.11+, aiohttp, SQLite, Playwright, pytest, asyncio

---

### Task 1: Introduce `HybridContentFetcher` compatibility shell

**Files:**
- Create: `core/hybrid_fetcher.py`
- Modify: `cli.py`
- Modify: `core/__init__.py`
- Test: `tests/core/test_hybrid_fetcher_compat.py`

**Step 1: Write the failing test**

```python
# tests/core/test_hybrid_fetcher_compat.py
import pytest

from core.hybrid_fetcher import HybridContentFetcher


@pytest.mark.asyncio
async def test_hybrid_fetcher_has_compatible_api():
    fetcher = HybridContentFetcher()
    assert hasattr(fetcher, "fetch_content")
    assert hasattr(fetcher, "fetch_html")
    await fetcher.close()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_hybrid_fetcher_compat.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'core.hybrid_fetcher'`

**Step 3: Write minimal implementation**

```python
# core/hybrid_fetcher.py
from core.fetcher import ContentFetcher


class HybridContentFetcher(ContentFetcher):
    """Compatibility shell; behavior matches existing ContentFetcher."""
    pass
```

Then update CLI import:
```python
# cli.py
from core.hybrid_fetcher import HybridContentFetcher
# self.fetcher = HybridContentFetcher()
```

Then export it:
```python
# core/__init__.py
from .hybrid_fetcher import HybridContentFetcher
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/core/test_hybrid_fetcher_compat.py -v`  
Expected: PASS

**Step 5: Commit**

```bash
git add core/hybrid_fetcher.py cli.py core/__init__.py tests/core/test_hybrid_fetcher_compat.py
git commit -m "feat: add hybrid fetcher compatibility shell"
```

### Task 2: Add page-type routing contract

**Files:**
- Modify: `core/hybrid_fetcher.py`
- Modify: `sites/site_69shuba.py`
- Test: `tests/core/test_hybrid_fetcher_routing.py`

**Step 1: Write the failing test**

```python
# tests/core/test_hybrid_fetcher_routing.py
import pytest
from core.hybrid_fetcher import HybridContentFetcher


@pytest.mark.asyncio
async def test_book_info_prefers_jina(monkeypatch):
    f = HybridContentFetcher()
    calls = []

    async def fake_jina(*args, **kwargs):
        calls.append("jina")
        return "ok"

    async def fake_direct(*args, **kwargs):
        calls.append("direct")
        return "ok"

    monkeypatch.setattr(f, "_fetch_with_jina", fake_jina)
    monkeypatch.setattr(f, "_fetch_with_custom_rules", fake_direct)

    await f.fetch_content("https://www.69shuba.com/book/55738.htm", page_type="book_info")
    assert calls[0] == "jina"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_hybrid_fetcher_routing.py::test_book_info_prefers_jina -v`  
Expected: FAIL with `TypeError` because `page_type` is not supported yet.

**Step 3: Write minimal implementation**

Add `page_type` argument with routing:
```python
# core/hybrid_fetcher.py
# book_info/chapter_list -> jina first
# chapter_content -> direct -> trafilatura -> jina
```

Update site calls:
```python
# sites/site_69shuba.py
# parse_novel_info -> page_type="book_info"
# parse_chapter_list -> page_type="chapter_list"
# download_chapter -> page_type="chapter_content"
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/core/test_hybrid_fetcher_routing.py -v`  
Expected: PASS

**Step 5: Commit**

```bash
git add core/hybrid_fetcher.py sites/site_69shuba.py tests/core/test_hybrid_fetcher_routing.py
git commit -m "feat: route fetch strategy by page type"
```

### Task 3: Add cookie persistence schema + database methods

**Files:**
- Modify: `models/schemas.py`
- Modify: `models/database.py`
- Test: `tests/models/test_cf_cookie_store.py`

**Step 1: Write the failing test**

```python
# tests/models/test_cf_cookie_store.py
from models.database import Database


def test_save_and_get_active_cookie(tmp_path):
    db = Database(str(tmp_path / "novels.db"))
    db.save_site_cookie(
        site="69shuba",
        cookie_jar='[{"name":"cf_clearance","value":"x"}]',
        user_agent="ua",
        expires_at=None,
    )
    row = db.get_active_site_cookie("69shuba")
    assert row is not None
    assert row["site"] == "69shuba"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/models/test_cf_cookie_store.py -v`  
Expected: FAIL with `AttributeError: 'Database' object has no attribute 'save_site_cookie'`

**Step 3: Write minimal implementation**

1. Add `CREATE_CF_COOKIES_SQL` and index in `models/schemas.py`.
2. Initialize new table in `Database._init_db`.
3. Implement:
   - `save_site_cookie(site, cookie_jar, user_agent, expires_at)`
   - `get_active_site_cookie(site)`
   - `mark_site_cookie_invalid(site)`

**Step 4: Run test to verify it passes**

Run: `pytest tests/models/test_cf_cookie_store.py -v`  
Expected: PASS

**Step 5: Commit**

```bash
git add models/schemas.py models/database.py tests/models/test_cf_cookie_store.py
git commit -m "feat: add persistent cookie store in sqlite"
```

### Task 4: Implement `CookieManager` with validity checks

**Files:**
- Create: `core/cookie_manager.py`
- Modify: `core/__init__.py`
- Test: `tests/core/test_cookie_manager.py`

**Step 1: Write the failing test**

```python
# tests/core/test_cookie_manager.py
from models.database import Database
from core.cookie_manager import CookieManager


def test_cookie_manager_marks_invalid(tmp_path):
    db = Database(str(tmp_path / "novels.db"))
    mgr = CookieManager(db)
    mgr.save_cookie("69shuba", '[{"name":"cf_clearance","value":"x"}]', "ua", None)
    assert mgr.get_valid_cookie("69shuba") is not None
    mgr.mark_invalid("69shuba")
    assert mgr.get_valid_cookie("69shuba") is None
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_cookie_manager.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'core.cookie_manager'`

**Step 3: Write minimal implementation**

```python
# core/cookie_manager.py
class CookieManager:
    def __init__(self, db): ...
    def get_valid_cookie(self, site): ...
    def save_cookie(self, site, cookie_jar, user_agent, expires_at): ...
    def mark_invalid(self, site): ...
```

Implement expiration check against `expires_at` if set.

**Step 4: Run test to verify it passes**

Run: `pytest tests/core/test_cookie_manager.py -v`  
Expected: PASS

**Step 5: Commit**

```bash
git add core/cookie_manager.py core/__init__.py tests/core/test_cookie_manager.py
git commit -m "feat: add cookie manager with invalidation and expiry checks"
```

### Task 5: Add `PlaywrightClient` and single-flight refresh lock

**Files:**
- Create: `core/playwright_client.py`
- Modify: `core/hybrid_fetcher.py`
- Modify: `requirements.txt`
- Test: `tests/core/test_refresh_singleflight.py`

**Step 1: Write the failing test**

```python
# tests/core/test_refresh_singleflight.py
import asyncio
import pytest
from core.hybrid_fetcher import HybridContentFetcher


@pytest.mark.asyncio
async def test_refresh_is_singleflight(monkeypatch):
    f = HybridContentFetcher()
    count = {"n": 0}

    async def fake_refresh(*args, **kwargs):
        count["n"] += 1
        await asyncio.sleep(0.05)
        return {"cookie_jar": "[]", "user_agent": "ua"}

    monkeypatch.setattr(f, "_refresh_cookie_internal", fake_refresh)

    await asyncio.gather(
        f._ensure_cookie_refresh("69shuba"),
        f._ensure_cookie_refresh("69shuba"),
        f._ensure_cookie_refresh("69shuba"),
    )
    assert count["n"] == 1
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_refresh_singleflight.py -v`  
Expected: FAIL because `_ensure_cookie_refresh` does not exist.

**Step 3: Write minimal implementation**

1. Add `playwright>=1.40.0` to `requirements.txt`.
2. Create `PlaywrightClient.refresh_site_cookie(site, base_url)` (real implementation).
3. In `HybridContentFetcher`, add per-site `asyncio.Lock`/task registry:
   - `_refresh_tasks: dict[str, asyncio.Task]`
   - `_ensure_cookie_refresh(site)` with task reuse.

**Step 4: Run test to verify it passes**

Run: `pytest tests/core/test_refresh_singleflight.py -v`  
Expected: PASS

**Step 5: Commit**

```bash
git add core/playwright_client.py core/hybrid_fetcher.py requirements.txt tests/core/test_refresh_singleflight.py
git commit -m "feat: add playwright cookie refresh with singleflight lock"
```

### Task 6: Implement degraded/recovering state transitions

**Files:**
- Modify: `core/hybrid_fetcher.py`
- Modify: `config/settings.py`
- Test: `tests/core/test_fetcher_state_transitions.py`

**Step 1: Write the failing test**

```python
# tests/core/test_fetcher_state_transitions.py
import pytest
from core.hybrid_fetcher import HybridContentFetcher


@pytest.mark.asyncio
async def test_three_403_switches_to_degraded(monkeypatch):
    f = HybridContentFetcher()

    async def fake_direct(*args, **kwargs):
        return None  # simulate blocked

    monkeypatch.setattr(f, "_fetch_chapter_direct", fake_direct)
    monkeypatch.setattr(f, "_fetch_with_jina", lambda *a, **k: "ok")

    for _ in range(3):
        await f.fetch_content("https://www.69shuba.com/txt/55738/1", page_type="chapter_content")

    assert f._site_states["69shuba"] == "degraded"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_fetcher_state_transitions.py -v`  
Expected: FAIL because state tracking is missing.

**Step 3: Write minimal implementation**

1. Add settings:
   - `CF_DEGRADE_THRESHOLD = 3`
   - `CF_RECOVERY_PROBE_SIZE = 5`
   - `CF_RECOVERY_SUCCESS_RATE = 0.8`
2. Implement per-site counters/state transitions in `HybridContentFetcher`.

**Step 4: Run test to verify it passes**

Run: `pytest tests/core/test_fetcher_state_transitions.py -v`  
Expected: PASS

**Step 5: Commit**

```bash
git add core/hybrid_fetcher.py config/settings.py tests/core/test_fetcher_state_transitions.py
git commit -m "feat: add degraded and recovering state transitions"
```

### Task 7: Add observability and safe fallback switch

**Files:**
- Modify: `config/settings.py`
- Modify: `core/hybrid_fetcher.py`
- Test: `tests/core/test_force_jina_switch.py`

**Step 1: Write the failing test**

```python
# tests/core/test_force_jina_switch.py
import pytest
from core.hybrid_fetcher import HybridContentFetcher


@pytest.mark.asyncio
async def test_force_jina_shortcuts_direct(monkeypatch):
    f = HybridContentFetcher(config={"force_jina": True})
    called = {"direct": 0, "jina": 0}

    async def direct(*args, **kwargs):
        called["direct"] += 1
        return "direct"

    async def jina(*args, **kwargs):
        called["jina"] += 1
        return "jina"

    monkeypatch.setattr(f, "_fetch_chapter_direct", direct)
    monkeypatch.setattr(f, "_fetch_with_jina", jina)

    result = await f.fetch_content("https://www.69shuba.com/txt/55738/1", page_type="chapter_content")
    assert result == "jina"
    assert called["direct"] == 0
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_force_jina_switch.py -v`  
Expected: FAIL because force switch is missing.

**Step 3: Write minimal implementation**

1. Add `FORCE_JINA = False` in `config/settings.py`.
2. In `HybridContentFetcher`, bypass direct fetch when force flag enabled.
3. Add structured logs for:
   - direct success/fail
   - jina fallback
   - refresh success/fail

**Step 4: Run test to verify it passes**

Run: `pytest tests/core/test_force_jina_switch.py -v`  
Expected: PASS

**Step 5: Commit**

```bash
git add config/settings.py core/hybrid_fetcher.py tests/core/test_force_jina_switch.py
git commit -m "feat: add force-jina fallback switch and fetch metrics logs"
```

### Task 8: End-to-end regression checks

**Files:**
- Test: `tests/integration/test_cli_regression.py`
- Modify: `README.md`

**Step 1: Write the failing integration test skeleton**

```python
# tests/integration/test_cli_regression.py
def test_placeholder():
    assert True
```

**Step 2: Run test to verify suite wiring**

Run: `pytest tests/integration/test_cli_regression.py -v`  
Expected: PASS (wiring check)

**Step 3: Add real regression cases**

1. `add` command chapter count not zero.
2. interrupted `download` resumes pending chapters.
3. `export` creates non-empty txt.

**Step 4: Run targeted + full suite**

Run: `pytest tests -v`  
Expected: PASS all tests.

**Step 5: Commit**

```bash
git add tests/integration/test_cli_regression.py README.md
git commit -m "test: add cli regression coverage for hybrid fetch flow"
```

## Notes for Executor

1. Use `@superpowers:executing-plans` for implementation.
2. Keep each task independent and shippable.
3. Do not batch multiple tasks into one commit.
4. If repository is missing `.git`, initialize or move to the correct worktree before commit steps.
