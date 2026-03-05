import asyncio

from core.hybrid_fetcher import HybridContentFetcher


async def _run_transition(fetcher):
    async def fake_direct(*args, **kwargs):
        return None, 403

    async def fake_trafilatura(*args, **kwargs):
        return None

    async def fake_jina(*args, **kwargs):
        return "ok"

    fetcher._fetch_chapter_direct = fake_direct
    fetcher._fetch_with_trafilatura = fake_trafilatura
    fetcher._fetch_with_jina = fake_jina

    for _ in range(3):
        await fetcher.fetch_content(
            "https://www.69shuba.com/txt/55738/1",
            page_type="chapter_content",
            clean_links=True,
        )


def test_three_failures_switch_to_degraded():
    fetcher = HybridContentFetcher()
    asyncio.run(_run_transition(fetcher))
    assert fetcher._site_states.get("69shuba") == "degraded"
