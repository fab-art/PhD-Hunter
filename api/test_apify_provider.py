import asyncio
from unittest.mock import AsyncMock

import httpx

from api import main


def test_apify_listing_maps_real_fields_to_app_contract():
    item = {
        "id": "daad_123",
        "title": "PhD Candidate in Digital Health",
        "institution": "University Hospital",
        "country": "DE",
        "city": "Berlin",
        "deadline": "2027-01-15",
        "postedDate": "2026-11-20",
        "field": "Medicine",
        "fundingSource": "DFG",
        "salaryInfo": "TV-L E13",
        "applicationUrl": "https://example.org/apply",
        "sourcePortal": "DAAD",
    }

    result = main._normalise_apify_opportunity(item)

    assert result["id"] == "daad_123"
    assert result["title"] == "PhD Candidate in Digital Health"
    assert result["institution"] == "University Hospital"
    assert result["country"] == "DE"
    assert result["deadline"] == "2027-01-15"
    assert result["url"] == "https://example.org/apply"
    assert result["source"] == "DAAD"
    assert result["fundingSource"] == "DFG"
    assert result["salaryInfo"] == "TV-L E13"


def test_apify_input_is_bounded_and_only_uses_supported_country_codes():
    payload = main._build_apify_input(
        "clinical research, precision medicine",
        ["Germany", "NL", "Unknown Country"],
    )

    assert payload["keywords"] == ["clinical research", "precision medicine"]
    assert payload["countries"] == ["DE", "NL"]
    assert payload["academicOnly"] is True
    assert payload["maxResultsPerSource"] == 25
    assert payload["maxTotalResults"] == 100
    assert "euraxess" in payload["enabledSources"]


def test_apify_source_is_reported_as_unconfigured_without_secret(monkeypatch):
    monkeypatch.delenv("APIFY_API_TOKEN", raising=False)
    assert main._apify_configured() is False


def test_apify_api_response_is_normalised(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [{
                "title": "PhD in Health Informatics",
                "institution": "University X",
                "country": "NL",
                "applicationUrl": "https://example.org/position",
                "sourcePortal": "AcademicTransfer",
            }]

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setenv("APIFY_API_TOKEN", "test-secret")
    monkeypatch.setattr(main.httpx, "AsyncClient", FakeClient)

    results = asyncio.run(main.search_apify("health informatics", ["NL"]))

    assert len(results) == 1
    assert results[0]["title"] == "PhD in Health Informatics"
    assert results[0]["url"] == "https://example.org/position"
    assert results[0]["source"] == "AcademicTransfer"

def test_country_filter_matches_iso_codes_and_full_names():
    assert main._country_matches("Germany", "DE")
    assert main._country_matches("DE", "Germany")
    assert main._country_matches("United Kingdom", "GB")
    assert main._country_matches("GB", "United Kingdom")
    assert not main._country_matches("Germany", "NL")
