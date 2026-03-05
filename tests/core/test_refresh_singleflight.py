import asyncio

from core.hybrid_fetcher import HybridContentFetcher
from models.database import Database


async def _run_singleflight(fetcher):
    count = {"n": 0}

    async def fake_refresh(site):
        count["n"] += 1
        await asyncio.sleep(0.05)
        return {"site": site}

    fetcher._refresh_cookie_internal = fake_refresh

    await asyncio.gather(
        fetcher._ensure_cookie_refresh("69shuba"),
        fetcher._ensure_cookie_refresh("69shuba"),
        fetcher._ensure_cookie_refresh("69shuba"),
    )
    return count["n"]


def test_refresh_is_singleflight(tmp_path):
    db = Database(str(tmp_path / "novels.db"))
    fetcher = HybridContentFetcher(db=db)
    runs = asyncio.run(_run_singleflight(fetcher))
    assert runs == 1


async def _run_refresh_backoff(fetcher):
    calls = {"n": 0}

    async def failing_refresh(site, base_url):
        calls["n"] += 1
        raise RuntimeError("boom")

    fetcher.playwright_client.refresh_site_cookie = failing_refresh

    await fetcher._ensure_cookie_refresh("69shuba")
    first_failures = fetcher._refresh_failures.get("69shuba", 0)

    # 立即重试应被 cooldown 拦截，不应再次调用 refresh
    await fetcher._ensure_cookie_refresh("69shuba")

    return calls["n"], first_failures, fetcher._next_refresh_allowed_at.get("69shuba", 0)


def test_refresh_failure_has_backoff(tmp_path):
    db = Database(str(tmp_path / "novels.db"))
    fetcher = HybridContentFetcher(db=db)

    calls, failures, next_allowed = asyncio.run(_run_refresh_backoff(fetcher))
    assert calls == 1
    assert failures == 1
    assert next_allowed > 0
