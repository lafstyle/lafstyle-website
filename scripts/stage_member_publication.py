"""Stage an approved member article without publishing the public site.

Run ONLY on a trusted private workstation with one publishing operator.
Public output contains approved excerpt and public metadata, never draft,
review, private sections or visual data. Do not use public Actions.
"""
import argparse
import hashlib
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote
from generate_member_column import validate_review, require

LIFF = "https://liff.line.me/2013387550-zi4LUFSL/article/"
DRAFT_KEY = re.compile(r"draft:[a-z0-9][a-z0-9-]{0,79}:[0-9a-f]{32}\Z")
PILOT = "line-sns-kpi"

def canonical(data):
    return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")

def digest(data):
    return hashlib.sha256(canonical(data)).hexdigest()

def kv(key, payload=None):
    account=os.environ["CF_ACCOUNT_ID"]
    namespace=os.environ["CF_JOURNAL_KV_ID"]
    require(all(re.fullmatch(r"[0-9a-fA-F]{32}",x) for x in (account,namespace)), "storage_config")
    url="https://api.cloudflare.com/client/v4/accounts/"+account+"/storage/kv/namespaces/"+namespace+"/values/"+quote(key,safe="")
    req=urllib.request.Request(url,data=payload,headers={
        "Authorization":"Bearer "+os.environ["CF_KV_API_TOKEN"],
        "Content-Type":"application/octet-stream"},method="GET" if payload is None else "PUT")
    try:
        with urllib.request.urlopen(req,timeout=60) as response:
            raw=response.read(8_000_001)
            require(len(raw)<=8_000_000,"storage_size")
            return json.loads(raw)
    except urllib.error.HTTPError as exc:
        if payload is None and exc.code==404: return None
        raise ValueError("storage_request") from None

def approved(draft, approval):
    require(isinstance(draft,dict) and draft.get("status")=="needs_human_review","draft_status")
    require(re.fullmatch(r"[0-9a-f]{64}",approval or "") is not None and digest(draft)==approval,"approval_digest")
    require(validate_review(draft["review"])==draft.get("score"),"review_score")
    a=draft["article"]
    for k in ("title","description","category","public_excerpt"):
        require(isinstance(a.get(k),str) and bool(a[k].strip()),"article_metadata")
    require(len(a["title"])<=180 and len(a["description"])<=500 and len(a["category"])<=40,"metadata_length")
    require(600<=len(re.sub(r"\s+","",a["public_excerpt"]))<=1800,"excerpt_length")
    require(isinstance(a.get("sections"),list) and 6<=len(a["sections"])<=12,"sections")
    require(all(isinstance(s,dict) and isinstance(s.get("heading"),str) and isinstance(s.get("body"),str) for s in a["sections"]),"section_schema")
    length=len(re.sub(r"\s+","","".join(s["body"] for s in a["sections"])))
    require(4000<=length<=8500,"body_length")
    require(isinstance(a.get("visuals"),list) and 1<=len(a["visuals"])<=4,"visuals")
    return a

def insert_once(s, marker, addition):
    require(s.count(marker)==1,"template_anchor")
    return s.replace(marker,marker+addition,1)

def remove_pilot_card(s, href):
    # Only the single direct article containing the exact pilot link.
    cards=list(re.finditer(r"<article\b[^>]*>[\s\S]*?</article>",s))
    matches=[m for m in cards if 'href="'+href+'"' in m.group(0)]
    require(len(matches)<=1,"pilot_card_count")
    if matches:
        m=matches[0]
        s=s[:m.start()]+s[m.end():]
    return s

def e(s):
    return html.escape(s,quote=True)

def public_files(root, a, slug, date):
    template=(root/"column"/PILOT/"index.html").read_text(encoding="utf-8")
    require(template.count("<body>")==1 and template.count("</head>")==1,"page_template")
    head=template.split("<body>",1)[0]
    head=re.sub(r"<title>[\s\S]*?</title>", "<title>"+e(a["title"])+"｜LaFS Journal</title>",head,count=1)
    head=re.sub(r'<meta name="description" content="[^"]*">',lambda m:'<meta name="description" content="'+e(a["description"])+'">',head,count=1)
    # Candidate remains non-indexed until the real publication step.
    title,category,description=map(e,(a["title"],a["category"],a["description"]))
    link=LIFF+slug
    excerpt="".join("<p>"+e(p).replace("\n","<br>")+"</p>" for p in re.split(r"\n\s*\n",a["public_excerpt"]) if p.strip())
    # No private field is interpolated into these outputs.
    body='<body><main><nav><a href="../">コラム一覧へ</a><a href="../members/">LINE限定コラム一覧へ</a></nav><p><span class="label">LINE登録者限定・一部公開</span></p><h1>'+title+'</h1><div class="cover"><small>LaFS JOURNAL / '+category+'</small><strong>'+title+'</strong><small>lafstyle.jp</small></div><article>'+excerpt+'</article><section class="gate"><span class="label">LINE登録者限定</span><h2>完全版で詳しく解説</h2><p>LaFS公式LINEの登録者は完全版をご覧いただけます。</p><a href="'+link+'" data-lafs-event="line_journal_click">LINEで完全版を無料で読む</a></section><footer><a href="../../#contact">マーケティングのご相談</a>　<a href="../../privacy/">プライバシーポリシー</a></footer></main></body></html>'
    listing=(root/"column/index.html").read_text(encoding="utf-8")
    library=(root/"column/members/index.html").read_text(encoding="utf-8")
    require("data-access=\"line\"" in listing and "lafs-line-journal" in listing,"listing_template")
    listing=remove_pilot_card(listing,PILOT+"/")
    library=remove_pilot_card(library,"../"+PILOT+"/")
    require('href="'+slug+'/"' not in listing and 'href="../'+slug+'/"' not in library,"duplicate_listing")
    card='<article data-category="'+category+'" data-access="line" data-published="'+date+'"><small>'+category+'</small><h2><a href="'+slug+'/">'+title+'</a></h2><p>LINE登録者限定｜'+description+'</p></article>'
    listing=insert_once(listing,"<h1>コラム</h1>",card)
    member='<article><div class="cover"><small>LaFS JOURNAL / '+category+'</small><strong>'+title+'</strong><small>lafstyle.jp</small></div><div class="content"><span class="tag">'+category+' / LINE登録者限定</span><h2>'+title+'</h2><p>'+description+'</p><a class="button secondary" href="../'+slug+'/">公開部分を読む</a><a class="button" href="'+link+'">LINEで完全版を読む</a></div></article>'
    library=insert_once(library,'<section class="grid" aria-label="限定コラム一覧">',member)
    return {"column/"+slug+"/index.html":head+body,"column/index.html":listing,"column/members/index.html":library}

def main():
    require(not os.getenv("GITHUB_ACTIONS") and not os.getenv("CI"),"private_runtime_required")
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--draft-key",required=True)
    p.add_argument("--approval-sha256")
    p.add_argument("--root",default=".")
    p.add_argument("--output")
    p.add_argument("--register",action="store_true")
    args=p.parse_args()
    require(DRAFT_KEY.fullmatch(args.draft_key) is not None,"draft_key")
    draft=kv(args.draft_key)
    require(isinstance(draft,dict),"draft_missing")
    if not args.approval_sha256:
        require(not args.register and not args.output,"approval_required")
        # Digest alone is NOT approval; review draft privately before approving it.
        print("Draft digest:",digest(draft))
        return
    a=approved(draft,args.approval_sha256)
    slug="line-"+args.approval_sha256[:24]
    root=Path(args.root).resolve()
    require(bool(args.output),"output_required")
    out=Path(args.output).resolve()
    require(not out.is_relative_to(root) and not root.is_relative_to(out) and not out.exists(),"isolated_output")
    require(not (root/"column"/slug).exists(),"existing_public_article")
    date=datetime.now(timezone(timedelta(hours=9))).date().isoformat()
    files=public_files(root,a,slug,date)
    for rel,content in files.items():
        dest=out/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(content,encoding="utf-8")
    manifest={"slug":slug,"approval_sha256":args.approval_sha256,
              "files":{rel:hashlib.sha256(content.encode("utf-8")).hexdigest() for rel,content in files.items()},
              "base":{rel:hashlib.sha256((root/rel).read_bytes()).hexdigest() for rel in files if (root/rel).is_file()},
              "status":"staged_not_published"}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    if args.register:
        # Immutable, content-addressed article keys. Single operator required.
        # KV is eventually consistent; a REST readback is not global propagation.
        private={k:a[k] for k in ("title","sections","visuals","sources")}
        key="article:"+slug
        previous=kv(key)
        require(previous is None or canonical(previous)==canonical(private),"existing_private_article")
        if previous is None:
            result=kv(key,canonical(private))
            require(result.get("success") is True,"storage_write")
        require(kv(key)==private,"storage_readback")
        manifest["status"]="private_registered_public_not_published"
        (out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print("Candidate staged:",slug,manifest["status"])
    # No git push, no broadcast, no public site write. Verify live LIFF access
    # and base file hashes before applying the reviewed candidate on latest main.

if __name__=="__main__":
    try:
        main()
    except Exception:
        print("Publication blocked. No public deployment or broadcast attempted.",file=sys.stderr)
        sys.exit(1)
