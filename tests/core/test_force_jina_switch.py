import asyncio

from core.hybrid_fetcher import HybridContentFetcher


async def _run_force(fetcher):
    called = {"direct": 0, "jina": 0}

    async def direct(*args, **kwargs):
        called["direct"] += 1
        return "direct", 200

    async def jina(*args, **kwargs):
        called["jina"] += 1
        return "jina"

    fetcher._fetch_chapter_direct = direct
    fetcher._fetch_with_jina = jina

    result = await fetcher.fetch_content(
        "https://www.69shuba.com/txt/55738/1",
        page_type="chapter_content",
    )
    return result, called


def test_force_jina_shortcuts_direct():
    fetcher = HybridContentFetcher(config={"force_jina": True})
    result, called = asyncio.run(_run_force(fetcher))

    assert result == "jina"
    assert called["direct"] == 0
    assert called["jina"] == 1
