"""Prepare/send one approved published LaFS Journal announcement.

Private runtime only. No scheduler is installed by this module.
Default is preview; --send additionally requires explicit approval of the
exact message and expected official account. Use one persistent local ledger.
Never delete or recreate that ledger to retry an uncertain send.
"""
import argparse
import hashlib
import html
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from uuid import uuid4

SITE="https://lafstyle.jp/column/"
LIFF="https://liff.line.me/2013387550-zi4LUFSL/article/"
SLUG=re.compile(r"line-[0-9a-f]{24}\Z")
API="https://api.line.me/v2/bot"
RETRY_SECONDS=23*3600
MIN_INTERVAL=7*86400

def require(ok,reason):
    if not ok:
        raise ValueError(reason)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def request(url, token=None, payload=None, retry=None):
    headers={"User-Agent":"LaFS-Journal/1.0","Cache-Control":"no-cache"}
    if token: headers["Authorization"]="Bearer "+token
    if payload is not None: headers["Content-Type"]="application/json"
    if retry: headers["X-Line-Retry-Key"]=retry
    req=urllib.request.Request(url,data=payload,headers=headers)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=30) as res:
            return res.status,res.headers,res.read(2_000_001)
    except urllib.error.HTTPError as exc:
        return exc.code,exc.headers,b""

class ArticlePage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.h1=[]
        self.inside=False
        self.links=set()
    def handle_starttag(self,tag,attrs):
        if tag=="h1": self.inside=True
        if tag=="a":
            href=dict(attrs).get("href")
            if href: self.links.add(href)
    def handle_endtag(self,tag):
        if tag=="h1": self.inside=False
    def handle_data(self,data):
        if self.inside: self.h1.append(data)

def message(item):
    require(isinstance(item,dict),"manifest")
    require(item.get("status")=="published_verified","publication_status")
    slug=item.get("slug")
    require(isinstance(slug,str) and SLUG.fullmatch(slug),"article_id")
    require(item.get("private_access_verified") is True,"member_access")
    title=item.get("title")
    description=item.get("description")
    require(isinstance(title,str) and 1<=len(title)<=180,"title")
    require(isinstance(description,str) and 1<=len(description)<=500,"description")
    url=SITE+slug+"/"
    require(item.get("url")==url,"public_url")
    text="【LaFS Journal｜LINE限定コラム】\n\n"+title+"\n\n"+description+"\n\n完全版はこちら\n"+LIFF+slug
    payload=json.dumps({"messages":[{"type":"text","text":text}]},ensure_ascii=False,separators=(",",":")).encode()
    return slug,url,payload,hashlib.sha256(payload).hexdigest()

def verify_public(item,slug,url):
    status,_,raw=request(url)
    require(status==200 and len(raw)<=2_000_000,"public_page")
    page=ArticlePage()
    page.feed(raw.decode("utf-8"))
    require("".join(page.h1).strip()==item["title"].strip(),"public_title")
    require(LIFF+slug in page.links,"public_liff_link")
    status,_,raw=request(SITE+"members/")
    require(status==200 and len(raw)<=2_000_000,"public_catalog")
    page=ArticlePage()
    page.feed(raw.decode("utf-8"))
    require(LIFF+slug in page.links,"catalog_liff_link")

def init_ledger(path):
    require(not path.exists(),"ledger_exists")
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    os.close(fd)
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE sends (slug TEXT PRIMARY KEY, digest TEXT NOT NULL, account TEXT NOT NULL, retry TEXT NOT NULL, started REAL NOT NULL, status TEXT NOT NULL, request_id TEXT)")
        db.commit()

def reserve(db,slug,digest,account,now):
    db.execute("BEGIN IMMEDIATE")
    try:
        row=db.execute("SELECT digest,account,retry,started,status FROM sends WHERE slug=?",(slug,)).fetchone()
        if row:
            require(row[0]==digest and row[1]==account,"message_changed")
            require(row[4]=="pending","already_accepted")
            require(0<=now-row[3]<RETRY_SECONDS,"retry_window_closed")
            retry=row[2]
        else:
            # Any unresolved send blocks another; enforce weekly maximum.
            require(not db.execute("SELECT 1 FROM sends WHERE status='pending' LIMIT 1").fetchone(),"unresolved_delivery")
            last=db.execute("SELECT MAX(started) FROM sends WHERE status='accepted'").fetchone()[0]
            require(last is None or now-last>=MIN_INTERVAL,"weekly_interval")
            retry=str(uuid4())
            db.execute("INSERT INTO sends VALUES (?,?,?,?,?,'pending',NULL)",(slug,digest,account,retry,now))
        db.commit()
        return retry
    except Exception:
        db.rollback()
        raise

def main():
    require(not os.getenv("GITHUB_ACTIONS") and not os.getenv("CI"),"private_runtime_required")
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest")
    p.add_argument("--ledger",required=True)
    p.add_argument("--init-ledger",action="store_true")
    p.add_argument("--send",action="store_true")
    p.add_argument("--approval-sha256")
    args=p.parse_args()
    path=Path(args.ledger).expanduser().resolve()
    require(not path.is_relative_to(Path(__file__).resolve().parents[1]),"private_ledger_path")
    if args.init_ledger:
        require(not args.send and not args.manifest,"init_only")
        init_ledger(path)
        print("Persistent send ledger initialized. Preserve it.")
        return
    require(path.is_file(),"existing_ledger_required")
    require(args.manifest,"manifest_required")
    item=json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    slug,url,payload,digest=message(item)
    if not args.send:
        print(json.loads(payload)["messages"][0]["text"])
        print("Message approval SHA256:",digest)
        print("Preview only: no message sent.")
        return
    require(os.getenv("LAFS_LINE_BROADCAST_ENABLED")=="YES","broadcast_disabled")
    require(args.approval_sha256==digest,"message_approval")
    token=os.environ["LINE_MESSAGING_ACCESS_TOKEN"]
    expected=os.environ["LINE_EXPECTED_BOT_USER_ID"]
    require(re.fullmatch(r"U[0-9a-fA-F]{32}",expected),"expected_account")
    # Check site and real bot identity before reserving a send.
    verify_public(item,slug,url)
    status,_,raw=request(API+"/info",token)
    require(status==200 and json.loads(raw).get("userId")==expected,"account_mismatch")
    status,_,_=request(API+"/message/validate/broadcast",token,payload)
    require(status==200,"line_validation")
    # The operator must check audience and remaining monthly budget before approval.
    # No automatic repeated requests, even on 429.
    with sqlite3.connect("file:"+str(path)+"?mode=rw",uri=True,timeout=30) as db:
        db.execute("PRAGMA synchronous=FULL")
        retry=reserve(db,slug,digest,expected,time.time())
        status,headers,_=request(API+"/message/broadcast",token,payload,retry)
        accepted_id=headers.get("x-line-accepted-request-id") if status==409 else headers.get("x-line-request-id")
        if status==200 or (status==409 and accepted_id):
            db.execute("UPDATE sends SET status='accepted',request_id=? WHERE slug=?",(accepted_id,slug))
            db.commit()
            print("LINE accepted request; delivery is not guaranteed.")
        else:
            raise ValueError("send_not_confirmed")

if __name__=="__main__":
    try:
        main()
    except Exception:
        print("Broadcast blocked or unconfirmed. Do not recreate ledger or use a new retry key; inspect LINE Manager before retry.",file=sys.stderr)
        sys.exit(1)
