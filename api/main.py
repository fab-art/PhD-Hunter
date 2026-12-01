from __future__ import annotations

import asyncio
import os
import re
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from phd_hunter.academic_scraper import AcademicScraper

app = FastAPI(
    title="PhD Hunter API",
    version="1.0.0",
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
    return {
        "id": _clean(item.get("link")) or f"{_clean(item.get('title'))}:{_clean(item.get('source'))}",
        "title": _clean(item.get("title")) or "Untitled opportunity",
        "country": _clean(item.get("country")) or "Location not specified",
        "date": _clean(item.get("date")) or "Not specified",
        "url": _clean(item.get("link")),
        "source": _clean(item.get("source")) or "Academic source",
        "institution": _clean(item.get("company")) or "Institution not listed",
    }


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "phd-hunter-api", "version": "1.0.0"}


@app.get("/api")
async def api_root() -> dict[str, str]:
    return {"name": "PhD Hunter API", "docs": "/docs", "health": "/health"}


@app.post("/api/search")
async def search_opportunities(payload: SearchRequest) -> dict[str, Any]:
    sources = [source for source in payload.sources if source in AcademicScraper.SOURCES]
    if not sources:
        raise HTTPException(status_code=422, detail="Select at least one supported academic source.")

    scraper = AcademicScraper()
    tasks = [
        scraper.scrape_source(source, payload.keywords, payload.max_pages)
        for source in sources
    ]
    try:
        results = await asyncio.wait_for(
            asyncio.gather(*tasks, return_exceptions=True), timeout=110
        )
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Search timed out. Try fewer pages.")

    opportunities: list[dict[str, str]] = []
    source_errors: list[str] = []
    for source, result in zip(sources, results):
        if isinstance(result, Exception):
            source_errors.append(f"{source}: {type(result).__name__}")
            continue
        opportunities.extend(_normalise(item) for item in result)

    country_filters = [country.casefold() for country in payload.countries if country.strip()]
    if country_filters:
        opportunities = [
            item for item in opportunities
            if any(country in item["country"].casefold() for country in country_filters)
        ]

    seen: set[str] = set()
    unique: list[dict[str, str]] = []
    for item in opportunities:
        key = (item["url"] or item["title"]).casefold()
        if key not in seen:
            seen.add(key)
            unique.append(item)

    return {
        "query": payload.keywords,
        "total": len(unique),
        "results": unique,
        "sources": sources,
        "warnings": source_errors,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
