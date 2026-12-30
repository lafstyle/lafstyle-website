"""Fetch a minimal editorial snapshot from Search Console; never emit raw unapproved queries."""
import json
import math
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from journal_search_context import PROPERTY, read_search_context

SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
ENDPOINT = "https://www.googleapis.com/webmasters/v3/sites/" + quote(PROPERTY, safe="") + "/searchAnalytics/query"
# Exact match only; no private names, URLs, email addresses or free-form queries are retained.
# These are predefined editorial terms, not assertions of market demand.
ALLOWED = frozenset((
    "lafs", "ラフス", "らふスタイル", "長野市 広告代理店",
    "マーケティング 支援", "マーケティング コンサル", "マーケティング 戦略",
    "sns 運用", "sns 運用代行", "sns 集客", "sns 採用",
    "meta 広告", "広告 運用", "広告 改善", "広告 費用対効果",
    "ホームページ 集客", "ホームページ 改善", "lp 改善",
    "line 公式アカウント", "line 集客", "採用 マーケティング",
    "顧客 獲得", "データ 分析", "マーケティング 研修"
))

def make_snapshot(payload, today, start, end):
    if not isinstance(payload,dict) or not isinstance(payload.get("rows",[]),list):
        raise ValueError("invalid response")
    clean=[]
    seen=set()
    for row in payload.get("rows",[]):
        keys=row["keys"]
        if not isinstance(keys,list) or len(keys)!=1 or not isinstance(keys[0],str):
            raise ValueError("invalid query dimensions")
        q=keys[0]
        if q not in ALLOWED:
            continue
        c,i,p=(row[k] for k in ("clicks","impressions","position"))
        if q in seen or any(type(v) not in (int,float) or not math.isfinite(v) for v in (c,i,p)):
            raise ValueError("invalid metrics")
        if int(c)!=c or int(i)!=i or not 0<=c<=i or i<1 or p<1:
            raise ValueError("invalid metrics")
        seen.add(q)
        clean.append({"query":q,"clicks":int(c),"impressions":int(i),"position":p})
    return {"source":"Google Search Console","property":PROPERTY,
            "date_from":start.isoformat(),"date_to":end.isoformat(),"retrieved_on":today.isoformat(),
            "rows":sorted(clean,key=lambda r:r["query"])}

def fetch_snapshot(session,today):
    end=today-timedelta(days=4)
    start=end-timedelta(days=27)
    response=session.post(ENDPOINT,json={"startDate":start.isoformat(),"endDate":end.isoformat(),
        "dimensions":["query"],"type":"web","dataState":"final","rowLimit":25000},
        timeout=30)
    response.raise_for_status()
    return make_snapshot(response.json(),today,start,end)

def main(output):
    target=Path(output)
    target.unlink(missing_ok=True)
    oauth_raw=os.getenv("GSC_OAUTH_CREDENTIALS_JSON")
    service_raw=os.getenv("GSC_SERVICE_ACCOUNT_JSON")
    if not oauth_raw and not service_raw:
        print("Search context unavailable: read-only credential not configured",flush=True)
        return
    try:
        from google.auth.transport.requests import AuthorizedSession
        if oauth_raw:
            from google.oauth2.credentials import Credentials
            info=json.loads(oauth_raw)
            if (info.get("type")!="authorized_user" or
                info.get("token_uri")!="https://oauth2.googleapis.com/token" or
                info.get("scopes")!=[SCOPE] or
                not all(isinstance(info.get(k),str) and info[k] for k in ("client_id","client_secret","refresh_token"))):
                raise ValueError("invalid read-only OAuth credential")
            credentials=Credentials.from_authorized_user_info(info,scopes=[SCOPE])
        else:
            from google.oauth2.service_account import Credentials
            info=json.loads(service_raw)
            if info.get("type")!="service_account" or info.get("token_uri")!="https://oauth2.googleapis.com/token":
                raise ValueError("unexpected credential type or endpoint")
            credentials=Credentials.from_service_account_info(info,scopes=[SCOPE])
        today=datetime.now(timezone(timedelta(hours=9))).date()
        with AuthorizedSession(credentials) as session:
            snapshot=fetch_snapshot(session,today)
        # File is created only after the network response has been sanitized.
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(snapshot,f,ensure_ascii=False)
        checked=read_search_context(target,today)
        if checked["status"]=="unavailable":
            raise ValueError("invalid snapshot")
        print("Search context validated; approved terms="+str(len(checked["rows"])),flush=True)
    except Exception:
        target.unlink(missing_ok=True)
        # Do not log exception text, API payloads, query strings or credentials.
        print("Search context unavailable: retrieval or validation failed",flush=True)

if __name__=="__main__":
    if len(sys.argv)!=2:
        raise SystemExit("usage: fetch_journal_search_context.py OUTPUT")
    main(sys.argv[1])
