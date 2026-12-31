"""Optional Search Console signals for evergreen topic ordering.
Never publish, change credentials, or send raw search queries to an AI.
"""
import math
import re
from datetime import date, timedelta
from urllib.parse import urlsplit

TOPIC_TERMS = {
    "Customer research": r"市場調査|顧客調査|顧客理解|リサーチ",
    "Recruitment marketing": r"採用|求人|応募",
    "Brand positioning": r"ブランディング|ブランド戦略|差別化",
    "Landing page improvement": r"LP改善|ランディングページ|CVR|ホームページ改善",
    "Content planning": r"コンテンツ|SEO|SNS運用|記事制作",
    "Lead nurturing": r"ナーチャリング|見込み客|商談化",
    "Pricing strategy": r"価格戦略|料金設定|値付け",
    "Advertising creative": r"広告クリエイティブ|広告素材|広告運用",
    "Customer retention": r"顧客維持|リピート|LTV",
    "Marketing organization": r"マーケティング組織|マーケティング戦略|外注",
    "Digital adoption in Japan": r"DX|デジタル化|業務効率化",
}

def summarize(rows):
    totals = {t: 0.0 for t in TOPIC_TERMS}
    for row in rows:
        keys = row.get("keys", [])
        if len(keys) != 1 or not isinstance(keys[0], str):
            continue
        impressions = float(row.get("impressions", 0))
        if not math.isfinite(impressions) or impressions < 0:
            continue
        matched = [t for t, pattern in TOPIC_TERMS.items() if re.search(pattern, keys[0], re.I)]
        if matched:
            for t in matched:
                totals[t] += impressions / len(matched)
    return totals

def scores(current, previous):
    a, b = summarize(current), summarize(previous)
    return {t: round(math.log1p(n) * (1 + min(1, max(0, (n-b[t])/max(b[t],20)))), 4)
            for t,n in a.items() if n >= 20}

def fetch_report(today=None):
    """OAuth user credentials; read-only, finalized 28-day windows."""
    import os
    if os.getenv("LAFS_GSC_ENABLED") != "YES":
        return {}, [], "disabled"
    try:
        import json
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import AuthorizedSession
        site = os.getenv("LAFS_GSC_PROPERTY", "sc-domain:lafstyle.jp")
        if site not in ("sc-domain:lafstyle.jp", "https://lafstyle.jp/"):
            return {}, [], "invalid_property"
        scope = "https://www.googleapis.com/auth/webmasters.readonly"
        info = json.loads(os.environ["LAFS_GSC_OAUTH_JSON"])
        if info.get("token_uri") != "https://oauth2.googleapis.com/token":
            return {}, [], "invalid_credentials"
        if not all(info.get(k) for k in ("refresh_token", "client_id", "client_secret")):
            return {}, [], "invalid_credentials"
        if info.get("scopes") != [scope]:
            return {}, [], "invalid_credentials"
        credentials = Credentials.from_authorized_user_info(info, scopes=[scope])
        from google.auth.transport.requests import Request
        credentials.refresh(Request())
        from urllib.parse import quote
        endpoint = "https://searchconsole.googleapis.com/webmasters/v3/sites/" + quote(site, safe="") + "/searchAnalytics/query"
        end = (today or date.today()) - timedelta(days=4)
        def get(last, dimension="query"):
            body = {"startDate": (last-timedelta(days=27)).isoformat(), "endDate": last.isoformat(),
                    "dimensions": [dimension], "type": "web", "dataState": "final", "rowLimit": 25000}
            with AuthorizedSession(credentials) as session:
                response = session.post(endpoint, json=body, timeout=30)
                response.raise_for_status()
                return response.json().get("rows", [])
        return scores(get(end), get(end-timedelta(days=28))), improvement_candidates(get(end, "page")), "ok"
    except Exception:
        return {}, [], "unavailable"

def choose_with_signals(topics, history, signals):
    from journal_history import choose_topic
    baseline = choose_topic(topics, history)
    used = [x.get("stock_topic") for x in history["generated"]]
    # Preserve the existing least-used rule. Demand only breaks usage ties.
    eligible = [t for t in topics if used.count(t) == used.count(baseline)]
    if not any(signals.get(t, 0) > 0 for t in eligible):
        return baseline
    return max(eligible, key=lambda t: (signals.get(t,0), t == baseline))

def fetch_signals(today=None):
    signal, _, status = fetch_report(today)
    return signal, status

def improvement_candidates(rows):
    """Advisory only; thresholds are internal heuristics, not Google benchmarks."""
    candidates = []
    for row in rows:
        keys = row.get("keys", [])
        if len(keys) != 1 or not isinstance(keys[0], str):
            continue
        u = urlsplit(keys[0])
        if u.scheme != "https" or u.netloc != "lafstyle.jp" or u.query or u.fragment:
            continue
        if not re.fullmatch(r"/column/(?!line-|members/)[a-z0-9-]+/", u.path):
            continue
        try:
            impressions, clicks, position = (float(row[k]) for k in ("impressions", "clicks", "position"))
        except (KeyError, ValueError, TypeError):
            continue
        if not all(math.isfinite(n) for n in (impressions, clicks, position)):
            continue
        if impressions < 100 or not 0 <= clicks <= impressions or position < 1:
            continue
        ctr = clicks / impressions
        reasons = []
        if 1 <= position <= 10 and ctr < .02:
            reasons.append("review_title_and_description")
        if 11 <= position <= 30:
            reasons.append("review_content_and_internal_links")
        if reasons:
            candidates.append({"path": u.path, "impressions": int(impressions), "clicks": int(clicks),
                               "ctr": round(ctr, 5), "position": round(position, 2), "reasons": reasons})
    return sorted(candidates, key=lambda x: (-x["impressions"], x["path"]))[:20]
