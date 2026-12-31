"""Restrict the SBA market-research reference to its actual contiguous chapter."""
import re
from urllib.parse import urlsplit

SBA_MARKET_PATH = "/business-guide/plan-your-business/market-research-competitive-analysis"
START = "Market research and competitive analysis Market research helps you find customers for your business."
END = "Write your business plan Your business plan is the foundation of your business."
REQUIRED = ("Use market research to find customers", "Use competitive analysis to find a market advantage", "Free small business data and trends")

def scoped_primary_text(url, text):
    """Fail closed if the observed chapter structure changes; never use the whole guide."""
    u = urlsplit(url)
    if u.hostname not in ("sba.gov", "www.sba.gov") or u.path.rstrip("/") != SBA_MARKET_PATH:
        return text
    normalized = re.sub(r"\s+", " ", text).strip()
    if normalized.count(START) != 1 or normalized.count(END) != 1:
        raise ValueError("SBA market research chapter boundary unavailable")
    start = normalized.index(START)
    end = normalized.index(END)
    if end <= start:
        raise ValueError("SBA market research chapter boundary order")
    chapter = normalized[start:end].strip()
    if not 1000 <= len(chapter) <= 12000:
        raise ValueError("SBA market research chapter length")
    if not all(chapter.count(marker) == 1 for marker in REQUIRED):
        raise ValueError("SBA market research chapter incomplete")
    positions = [chapter.index(marker) for marker in REQUIRED]
    if positions != sorted(positions):
        raise ValueError("SBA market research chapter order")
    # Adjacent business-plan, funding and franchise chapters must never leak.
    if any(marker in chapter for marker in ("Lean startup business plans", "The break-even point is the point at which", "Franchise Disclosure Document")):
        raise ValueError("SBA market research chapter contains adjacent material")
    return chapter
