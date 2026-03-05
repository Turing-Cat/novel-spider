import asyncio

from core.hybrid_fetcher import HybridContentFetcher


def test_hybrid_fetcher_has_compatible_api():
    fetcher = HybridContentFetcher()
    assert hasattr(fetcher, "fetch_content")
    assert hasattr(fetcher, "fetch_html")
    asyncio.run(fetcher.close())
