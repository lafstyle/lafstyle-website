"""Read-only integration gate. Produces a candidate, never deploys."""
import argparse, hashlib, json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from audit_publication import article_digest
from connect_publication import validate, require
from stage_publication import build

def prepare(root, original, repair, work):
    article=json.loads((repair/'candidate-article.json').read_text())
    result=json.loads((repair/'repair-result.json').read_text())
    proof=result.get('primary_source_check',{})
    require(proof.get('version')=='STEP38-23' and proof.get('article_sha256')==article_digest(article),'Article proof mismatch')
    sources=proof.get('sources',[])
    require(bool(sources) and {x['url'] for x in sources}==set(article['sources']),'Source mismatch')
    for x in sources:
        require(hashlib.sha256(x['primary_text'].encode()).hexdigest()==x['sha256'],'Source digest mismatch')
        require(timedelta(0)<=datetime.now(timezone.utc)-datetime.fromisoformat(x['retrieved_at'])<=timedelta(hours=24),'Source evidence expired')
    work.mkdir(parents=True,exist_ok=False)
    validate(repair,original,work/'review')
    report=build(root,repair/'preview',work/'review',work/'candidate',approved=True)
    report['deployment_enabled']=False
    (work/'result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('root','original','repair','work'): p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args(); print(json.dumps(prepare(a.root,a.original,a.repair,a.work),ensure_ascii=False))
