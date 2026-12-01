import asyncio

from api import main


def test_normalise_creates_stable_ids_and_safe_defaults():
    item = main._normalise({"title": "  PhD in Pharmacy ", "source": "findaphd"})
    assert item["title"] == "PhD in Pharmacy"
    assert item["id"]
    assert item["country"] == "Location not specified"
    assert item["url"] == ""


def test_search_returns_partial_results_when_one_source_fails(monkeypatch):
    class FakeScraper:
        SOURCES = {"scholarshipdb": {}, "findaphd": {}}

        async def scrape_source(self, source, keywords, pages):
            if source == "findaphd":
                raise RuntimeError("upstream unavailable")
            return [{
                "title": "Funded PhD in Pharmacy",
                "link": "https://example.org/phd",
                "source": source,
                "country": "Canada",
            }]

    monkeypatch.setattr(main, "AcademicScraper", FakeScraper)
    main._SEARCH_CACHE.clear()
    payload = main.SearchRequest(keywords="pharmacy", countries=[], max_pages=1)
    result = asyncio.run(main.search_opportunities(payload))

    assert result["total"] == 1
    assert result["results"][0]["title"] == "Funded PhD in Pharmacy"
    assert result["sources"] == ["scholarshipdb"]
    assert result["warnings"] == ["findaphd: RuntimeError"]


def test_search_uses_short_lived_cache(monkeypatch):
    calls = {"count": 0}

    class FakeScraper:
        SOURCES = {"scholarshipdb": {}}

        async def scrape_source(self, source, keywords, pages):
            calls["count"] += 1
            return [{"title": "PhD listing", "link": "https://example.org/one", "source": source}]

    monkeypatch.setattr(main, "AcademicScraper", FakeScraper)
    main._SEARCH_CACHE.clear()
    payload = main.SearchRequest(keywords="cache test", sources=["scholarshipdb"], max_pages=1)
    first = asyncio.run(main.search_opportunities(payload))
    second = asyncio.run(main.search_opportunities(payload))

    assert calls["count"] == 1
    assert first["cached"] is False
    assert second["cached"] is True
