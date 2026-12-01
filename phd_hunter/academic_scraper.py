#!/usr/bin/env python3
"""Resilient HTML discovery adapters for public academic opportunity sources."""

import asyncio
from typing import Dict, List
from urllib.parse import quote

import httpx
from bs4 import BeautifulSoup


class AcademicScraper:
    SOURCES = {
        "scholarshipdb": {
            "url": "https://scholarshipdb.net/scholarships/Program-PhD",
            "selectors": {
                "title": "h4 a",
                "country": ".list-unstyled a.text-success",
                "date": ".list-unstyled span.text-muted",
                "link": ".list-unstyled h4 a",
            },
            "base_url": "https://scholarshipdb.net",
        },
        "findaphd": {
            "url": "https://www.findaphd.com/phds/",
            "selectors": {
                "title": ".phd-result__details h4 a",
                "country": ".country-flag",
                "date": ".phd-result__details .small",
                "link": ".phd-result__details h4 a",
            },
            "base_url": "https://www.findaphd.com",
        },
    }
    USER_AGENT = (
        "Mozilla/5.0 (compatible; PhD-Hunter/1.0; academic opportunity discovery)"
    )

    async def _get_page(self, client: httpx.AsyncClient, url: str, params: dict):
        last_error = None
        for attempt in range(3):
            try:
                response = await client.get(url, params=params)
                if response.status_code == 429 or response.status_code >= 500:
                    response.raise_for_status()
                response.raise_for_status()
                return response
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
                last_error = exc
                status = getattr(getattr(exc, "response", None), "status_code", None)
                retryable = status is None or status == 429 or status >= 500
                if not retryable or attempt == 2:
                    break
                retry_after = getattr(getattr(exc, "response", None), "headers", {}).get("Retry-After")
                try:
                    delay = min(float(retry_after), 4.0) if retry_after else 0.6 * (2 ** attempt)
                except (TypeError, ValueError):
                    delay = 0.6 * (2 ** attempt)
                await asyncio.sleep(delay)
        raise last_error or RuntimeError("Academic source request failed")

    async def scrape_source(self, source: str, keywords: str, max_pages: int = 5) -> List[Dict]:
        if source not in self.SOURCES:
            return []
        config = self.SOURCES[source]
        query = " ".join(part.strip() for part in keywords.split(",") if part.strip())
        positions: List[Dict] = []
        timeout = httpx.Timeout(connect=8.0, read=18.0, write=8.0, pool=8.0)
        limits = httpx.Limits(max_connections=4, max_keepalive_connections=2)
        async with httpx.AsyncClient(
            timeout=timeout,
            limits=limits,
            headers={"User-Agent": self.USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
            follow_redirects=True,
        ) as client:
            for page in range(1, max_pages + 1):
                try:
                    response = await self._get_page(
                        client, config["url"], {"Keywords" if source == "findaphd" else "q": query,
                                                 "PG" if source == "findaphd" else "page": page}
                    )
                except (httpx.HTTPError, RuntimeError):
                    # Keep results from successful pages; the API reports source-level partial failure.
                    if not positions:
                        raise
                    break

                soup = BeautifulSoup(response.text, "html.parser")
                for anchor in soup.select(config["selectors"]["title"]):
                    title = anchor.get_text(" ", strip=True)
                    if not title:
                        continue
                    href = anchor.get("href", "")
                    link = href if href.startswith(("http://", "https://")) else config["base_url"] + href
                    container = anchor
                    for _ in range(4):
                        if container.parent is None:
                            break
                        container = container.parent
                    country_node = container.select_one(config["selectors"]["country"])
                    date_node = container.select_one(config["selectors"]["date"])
                    country = ""
                    if country_node:
                        country = country_node.get("title") or country_node.get_text(" ", strip=True)
                    positions.append({
                        "title": title,
                        "country": country,
                        "date": date_node.get_text(" ", strip=True) if date_node else "",
                        "link": link,
                        "source": source,
                    })
                if not soup.select(config["selectors"]["title"]):
                    break
                if page < max_pages:
                    await asyncio.sleep(0.35)
        return positions

    async def scrape_all_sources(self, keywords: str, max_pages: int = 5) -> List[Dict]:
        results = await asyncio.gather(
            *(self.scrape_source(source, keywords, max_pages) for source in self.SOURCES),
            return_exceptions=True,
        )
        return [item for result in results if isinstance(result, list) for item in result]
