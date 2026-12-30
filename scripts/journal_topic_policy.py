"""Conservative news selection for LaFS's business-facing journal.

RSS feed labels are not evidence of relevance: broad and redirected feeds may
return consumer stories. Use actual official URL and title, not article-body
keywords (which may come from site navigation or incidental mentions).
This is a first-pass eligibility screen, not a substitute for editorial review.
"""
import re
from urllib.parse import urlsplit

SOURCE_SCOPE_ISSUE = 'Announcement is outside LaFS business editorial scope'
BUSINESS_TITLE = re.compile(
    r'\b(?:ads|advertis\w*|marketing|analytics|e[\s-]?commerce|commerce|'
    r'merchants?|conversions?|search console|search rankings?|search results|'
    r'lead generation|customer acquisition|customer retention|'
    r'recruitment|hiring|employers?|publishers?|seo|business(?:es)?)\b'
    r'|マーケティング|広告|集客|顧客獲得|顧客維持|採用|検索順位|検索結果|アクセス解析|事業者|販売促進',
    re.I,
)
PERSONAL_TITLE = re.compile(
    r'\bresolutions?\b|\bworkouts?\b|\bexercise goals?\b|\bmeal plans?\b|'
    r'\bpersonal finances?\b|\bpersonal goals?\b|\btravel itinerar\w*\b'
    r'|新年の抱負|家計管理|運動習慣|個人の目標',
    re.I,
)
OFFICIAL_DOMAINS = ('google.com', 'blog.google', 'fb.com', 'meta.com', 'microsoft.com')

def eligible_business_news(record):
    if not isinstance(record, dict):
        return False
    title = record.get('title')
    url = record.get('url')
    if not isinstance(title, str) or not title.strip() or not isinstance(url, str):
        return False
    try:
        u = urlsplit(url)
        host = (u.hostname or '').lower()
        if u.scheme != 'https' or u.username or u.password or u.port not in (None, 443):
            return False
    except ValueError:
        return False
    if not any(host == d or host.endswith('.'+d) for d in OFFICIAL_DOMAINS):
        return False
    explicit_business = bool(BUSINESS_TITLE.search(title))
    if PERSONAL_TITLE.search(title) and not explicit_business:
        return False
    path = u.path.lower().rstrip('/') + '/'
    specialized = (
        (host == 'developers.google.com' and path.startswith('/search/blog/'))
        or (host == 'blog.google' and any(path.startswith(p) for p in (
            '/products/ads-commerce/', '/products/marketingplatform/',
            '/products-and-platforms/products/ads-commerce/',
            '/products-and-platforms/products/marketingplatform/',
        )))
        or host == 'about.ads.microsoft.com'
    )
    return specialized or explicit_business
