from __future__ import annotations

import asyncio
import hashlib
import os
import re
import time
from typing import Any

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
    sources: list[str] = Field(default_factory=lambda: ["scholarshipdb", "findaphd"])


def _clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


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
SOURCE_TIMEOUT_SECONDS = 38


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


@app.post("/api/search")
async def search_opportunities(payload: SearchRequest) -> dict[str, Any]:
    sources = list(dict.fromkeys(
        source for source in payload.sources if source in AcademicScraper.SOURCES
    ))
    if not sources:
        raise HTTPException(status_code=422, detail="Select at least one supported academic source.")

    keywords = _clean(payload.keywords)
    countries = sorted({country.strip().casefold() for country in payload.countries if country.strip()})
    cache_key = hashlib.sha256(
        f"{keywords.casefold()}|{','.join(countries)}|{payload.max_pages}|{','.join(sources)}".encode()
    ).hexdigest()
    now = time.monotonic()
    cached = _SEARCH_CACHE.get(cache_key)
    if cached and now - cached[0] < CACHE_TTL_SECONDS:
        return {**cached[1], "cached": True}

    scraper = AcademicScraper()
    source_results = await asyncio.gather(
        *(_scrape_one(scraper, source, keywords, payload.max_pages) for source in sources)
    )
    opportunities: list[dict[str, str]] = []
    warnings: list[str] = []
    successful_sources: list[str] = []
    for source, rows, error in source_results:
        if error:
            warnings.append(error)
            continue
        successful_sources.append(source)
        opportunities.extend(_normalise(item) for item in rows)

    if countries:
        opportunities = [
            item for item in opportunities
            if any(country in item["country"].casefold() for country in countries)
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
