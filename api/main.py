from __future__ import annotations

import asyncio
import hashlib
import os
import re
import time
from typing import Any

import httpx

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from phd_hunter.academic_scraper import AcademicScraper

app = FastAPI(
    title="PhD Hunter API",
    version="1.1.0",
    description="Academic opportunity discovery API for PhD Hunter.",
)

allowed_origins = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "*").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if "*" in allowed_origins else allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


class SearchRequest(BaseModel):
    keywords: str = Field(min_length=2, max_length=300)
    countries: list[str] = Field(default_factory=list, max_length=20)
    max_pages: int = Field(default=2, ge=1, le=5)
    sources: list[str] = Field(default_factory=lambda: ["apify_eu_jobs", "scholarshipdb", "findaphd"])


def _clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _country_matches(selected: str, listing_country: str) -> bool:
    selected = selected.strip().casefold()
    listing_country = listing_country.strip().casefold()
    code = COUNTRY_CODES.get(selected, selected.upper() if len(selected) == 2 else "")
    country_name = COUNTRY_NAMES.get(code, "").casefold()
    return selected in listing_country or (bool(code) and code.casefold() in listing_country) or (bool(country_name) and country_name in listing_country)


def _apify_configured() -> bool:
    return bool(os.getenv("APIFY_API_TOKEN", "").strip())


def _build_apify_input(keywords: str, countries: list[str]) -> dict[str, Any]:
    terms = [term.strip() for term in re.split(r"[,;]", keywords) if term.strip()]
    codes = []
    for country in countries:
        value = country.strip()
        code = value.upper() if len(value) == 2 and value.isalpha() else COUNTRY_CODES.get(value.casefold())
        if code and code not in codes:
            codes.append(code)
    return {
        "keywords": terms[:8] or [keywords.strip()],
        "countries": codes,
        "translateKeywords": True,
        "euresKeywordScope": "title",
        "academicOnly": True,
        "maxResultsPerSource": 25,
        "maxTotalResults": 100,
        "enabledSources": [
            "eures", "daad", "eurosciencejobs", "universitypositions",
            "inomics", "academictransfer", "jobsacuk", "naturecareers", "cnrs", "euraxess",
        ],
        "postedWithinDays": 0,
        "incrementalMode": False,
        "proxyConfiguration": {"useApifyProxy": False},
        "debug": False,
    }


def _normalise_apify_opportunity(item: dict[str, Any]) -> dict[str, Any]:
    title = _clean(item.get("title")) or "Untitled opportunity"
    url = _clean(item.get("applicationUrl") or item.get("url") or item.get("link"))
    source = _clean(item.get("sourcePortal") or item.get("source")) or "Apify academic jobs"
    return {
        "id": _clean(item.get("id")) or url or hashlib.sha1(f"{title}:{source}".encode()).hexdigest(),
        "title": title,
        "country": _clean(item.get("country")) or "Location not specified",
        "date": _clean(item.get("postedDate") or item.get("deadline")) or "Not specified",
        "deadline": _clean(item.get("deadline")),
        "postedDate": _clean(item.get("postedDate")),
        "url": url,
        "source": source,
        "institution": _clean(item.get("institution")) or "Institution not listed",
        "field": _clean(item.get("field")),
        "fundingSource": _clean(item.get("fundingSource")),
        "salaryInfo": _clean(item.get("salaryInfo")),
        "salaryMonthlyEur": item.get("salaryMonthlyEur"),
        "city": _clean(item.get("city")),
        "jobType": _clean(item.get("jobType")),
        "requiredDegree": _clean(item.get("requiredDegree")),
        "workingLanguage": _clean(item.get("workingLanguage")),
        "description": _clean(item.get("descriptionRaw")),
        "scrapedAt": _clean(item.get("scrapedAt")),
    }


async def search_apify(keywords: str, countries: list[str]) -> list[dict[str, Any]]:
    token = os.getenv("APIFY_API_TOKEN", "").strip()
    if not token:
        raise RuntimeError("APIFY_API_TOKEN is not configured")
    timeout = httpx.Timeout(110.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            APIFY_ACTOR_URL,
            params={"timeout": 110},
            headers={"Authorization": f"Bearer {token}"},
            json=_build_apify_input(keywords, countries),
        )
        response.raise_for_status()
        data = response.json()
    if not isinstance(data, list):
        raise ValueError("Apify returned an unexpected dataset response")
    return [_normalise_apify_opportunity(item) for item in data if isinstance(item, dict)]


def _normalise(item: dict[str, Any]) -> dict[str, str]:
    link = _clean(item.get("link"))
    title = _clean(item.get("title")) or "Untitled opportunity"
    source = _clean(item.get("source")) or "Academic source"
    stable_id = link or hashlib.sha1(f"{title}:{source}".encode()).hexdigest()
    return {
        "id": stable_id,
        "title": title,
        "country": _clean(item.get("country")) or "Location not specified",
        "date": _clean(item.get("date")) or "Not specified",
        "url": link,
        "source": source,
        "institution": _clean(item.get("company")) or "Institution not listed",
    }


# Short-lived in-process cache reduces repeat scraping and cushions upstream rate limits.
_SEARCH_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
CACHE_TTL_SECONDS = 600
CACHE_MAX_ENTRIES = 128
SOURCE_TIMEOUT_SECONDS = 112
APIFY_ACTOR_URL = "https://api.apify.com/v2/acts/scholarstack~eu-academic-research-jobs-aggregator/run-sync-get-dataset-items"
COUNTRY_CODES = {
    "germany": "DE", "netherlands": "NL", "france": "FR", "austria": "AT",
    "switzerland": "CH", "belgium": "BE", "sweden": "SE", "denmark": "DK",
    "finland": "FI", "norway": "NO", "italy": "IT", "spain": "ES",
    "poland": "PL", "czech republic": "CZ", "hungary": "HU", "portugal": "PT",
    "ireland": "IE", "greece": "GR", "romania": "RO", "slovakia": "SK",
    "slovenia": "SI", "croatia": "HR", "luxembourg": "LU", "estonia": "EE",
    "latvia": "LV", "lithuania": "LT", "united kingdom": "GB", "uk": "GB",
}
COUNTRY_NAMES = {code: name.title() for name, code in COUNTRY_CODES.items() if name != "uk"}


async def _scrape_one(scraper: AcademicScraper, source: str, keywords: str, pages: int):
    try:
        rows = await asyncio.wait_for(
            scraper.scrape_source(source, keywords, pages),
            timeout=SOURCE_TIMEOUT_SECONDS,
        )
        return source, rows, None
    except Exception as exc:
        return source, [], f"{source}: {type(exc).__name__}"


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "phd-hunter-api", "version": "1.1.0"}


@app.get("/api")
async def api_root() -> dict[str, str]:
    return {"name": "PhD Hunter API", "docs": "/docs", "health": "/health"}


@app.get("/api/sources")
async def list_sources() -> dict[str, Any]:
    return {
        "sources": [
            {"id": "apify_eu_jobs", "name": "EU Academic Jobs API", "type": "api", "configured": _apify_configured(), "portals": ["EURES", "DAAD", "EuroScienceJobs", "UniversityPositions", "INOMICS", "AcademicTransfer", "jobs.ac.uk", "Nature Careers", "CNRS", "EURAXESS"]},
            {"id": "scholarshipdb", "name": "ScholarshipDB", "type": "public_web_source", "configured": True},
            {"id": "findaphd", "name": "FindAPhD", "type": "public_web_source", "configured": True},
        ]
    }


@app.post("/api/search")
async def search_opportunities(payload: SearchRequest) -> dict[str, Any]:
    sources = list(dict.fromkeys(
        source for source in payload.sources if source in AcademicScraper.SOURCES or source == "apify_eu_jobs"
    ))
    if not sources:
        raise HTTPException(status_code=422, detail="Select at least one supported academic source.")

    keywords = _clean(payload.keywords)
    countries = sorted({(COUNTRY_CODES.get(country.strip().casefold()) or country.strip()).casefold() for country in payload.countries if country.strip()})
    cache_key = hashlib.sha256(
        f"{keywords.casefold()}|{','.join(countries)}|{payload.max_pages}|{','.join(sources)}|apify={_apify_configured()}".encode()
    ).hexdigest()
    now = time.monotonic()
    cached = _SEARCH_CACHE.get(cache_key)
    if cached and now - cached[0] < CACHE_TTL_SECONDS:
        return {**cached[1], "cached": True}

    scraper = AcademicScraper()
    async def run_provider(source: str):
        if source == "apify_eu_jobs":
            if not _apify_configured():
                return source, [], "apify_eu_jobs: APIFY_API_TOKEN is not configured"
            try:
                rows = await asyncio.wait_for(search_apify(keywords, payload.countries), timeout=SOURCE_TIMEOUT_SECONDS)
                return source, rows, None
            except Exception as exc:
                return source, [], f"apify_eu_jobs: {type(exc).__name__}"
        return await _scrape_one(scraper, source, keywords, payload.max_pages)

    source_results = await asyncio.gather(*(run_provider(source) for source in sources))
    opportunities: list[dict[str, Any]] = []
    warnings: list[str] = []
    successful_sources: list[str] = []
    for source, rows, error in source_results:
        if error:
            warnings.append(error)
            continue
        successful_sources.append(source)
        if source == "apify_eu_jobs":
            opportunities.extend(rows)
        else:
            opportunities.extend(_normalise(item) for item in rows)

    if countries:
        opportunities = [
            item for item in opportunities
            if any(_country_matches(country, item["country"]) for country in countries)
        ]

    seen: set[str] = set()
    unique: list[dict[str, str]] = []
    for item in opportunities:
        key = item["url"].casefold() or item["title"].casefold()
        if key not in seen:
            seen.add(key)
            unique.append(item)

    response = {
        "query": keywords,
        "total": len(unique),
        "results": unique,
        "sources": successful_sources,
        "warnings": warnings,
        "cached": False,
        "providerDetails": {"apify_eu_jobs": "configured" if _apify_configured() else "needs_api_token"},
    }
    if successful_sources:
        if len(_SEARCH_CACHE) >= CACHE_MAX_ENTRIES:
            oldest = min(_SEARCH_CACHE, key=lambda key: _SEARCH_CACHE[key][0])
            _SEARCH_CACHE.pop(oldest, None)
        _SEARCH_CACHE[cache_key] = (now, response)
    return response


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
