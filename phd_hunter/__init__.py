"""Public package exports loaded lazily to keep API imports lightweight."""

__version__ = "1.0.0"
__author__ = "PhD-Hunter Contributors"
__email__ = "contributors@phd-hunter.org"

__all__ = ["PhDHunter", "LinkedInScraper", "AcademicScraper", "load_credentials"]


def __getattr__(name):
    if name in {"PhDHunter", "load_credentials"}:
        from .core import PhDHunter, load_credentials
        return {"PhDHunter": PhDHunter, "load_credentials": load_credentials}[name]
    if name == "LinkedInScraper":
        from .linkedin_scraper import LinkedInScraper
        return LinkedInScraper
    if name == "AcademicScraper":
        from .academic_scraper import AcademicScraper
        return AcademicScraper
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
