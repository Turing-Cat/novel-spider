import asyncio

from core.hybrid_fetcher import HybridContentFetcher


def test_book_info_prefers_jina(monkeypatch):
    fetcher = HybridContentFetcher()
    calls = []

    async def fake_jina(*args, **kwargs):
        calls.append("jina")
        return "ok"

    async def fake_super(*args, **kwargs):
        calls.append("super")
        return "fallback"

    monkeypatch.setattr(fetcher, "_fetch_with_jina", fake_jina)
    monkeypatch.setattr(fetcher, "_fetch_with_custom_rules", fake_super)

    result = asyncio.run(
        fetcher.fetch_content(
            "https://www.69shuba.com/book/55738.htm",
            page_type="book_info",
            skip_validation=True,
        )
    )

    assert result == "ok"
    assert calls[0] == "jina"
