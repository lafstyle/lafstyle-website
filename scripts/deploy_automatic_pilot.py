"""Publish only a reviewed dry-run candidate, with stale-base protection."""
import hashlib, json, os, re, shutil, subprocess, time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.request import Request, urlopen
from bs4 import BeautifulSoup
from audit_publication import article_digest
from connect_publication import require, CHECKS
from journal_history import restore, load_history, record_published

def read(p): return json.loads(p.read_text())
def git(*args): return subprocess.check_output(['git', *args], text=True).strip()

def main():
    base=Path(os.environ['RUNNER_TEMP']); pilot=base/'pilot'; out=pilot/'automatic-output'; candidate=out/'candidate'
    result=read(out/'result.json'); repair=read(pilot/'repair-output/repair-result.json'); article=read(out/'review/article.json'); old=read(base/'original/article.json'); quality=read(out/'review/quality-report.json')
    require(result['approved_candidate'] is True and result['deployment_enabled'] is False and result['statistics_test'] is False,'Candidate gate')
    require(repair['status']=='review_candidate' and repair['preview_generated'] is True,'Repair gate')
    score=repair['revised_score']; final=repair['attempts'][-1]; ai=final['independent_review']
    require(type(score) is int and 90<=score<=100 and set(ai['checks'])==CHECKS and all(v=='pass' for v in ai['checks'].values()) and not ai['issues'] and not final['issues'],'Quality gate')
    require(final['rescore']['score']==score and not final['rescore']['blocking_issues'] and quality['history'][-1]['score']==score and quality['automatic_checks_passed'] is True,'Rescore gate')
    require({k:v for k,v in article.items() if k not in ('body','description')}=={k:v for k,v in old.items() if k not in ('body','description')},'Source run mismatch')
    proof=repair['primary_source_check']; require(proof['article_sha256']==article_digest(article),'Article digest mismatch')
    require(bool(proof['sources']) and {x['url'] for x in proof['sources']}==set(article['sources']),'Source gate')
    for x in proof['sources']:
        require(hashlib.sha256(x['primary_text'].encode()).hexdigest()==x['sha256'] and timedelta(0)<=datetime.now(timezone.utc)-datetime.fromisoformat(x['retrieved_at'])<=timedelta(hours=24),'Source proof expired or invalid')
    slug='journal-'+hashlib.sha256(article['title'].encode()).hexdigest()[:12]; rel='column/'+slug; url='https://lafstyle.jp/'+rel+'/'
    require(result['url']==url and not Path(rel).exists(),'Duplicate or URL mismatch')
    # Compare candidate base against current main using the dry-run commit supplied by GitHub.
    require(git('rev-parse','HEAD')==os.environ['TEST_HEAD_SHA'],'Main changed since dry run; repeat dry run')
    restore(); history=load_history(); run=os.environ['SOURCE_RUN']
    require(any(x.get('run_id')==run and x.get('title')==article['title'] for x in history['generated']) and not any(x.get('run_id')==run or x.get('url')==url for x in history['published']),'History gate')
    allowed={'index.html','column/index.html','sitemap.xml','llms.txt'}; files=result['files']
    require(set(files)=={str(p.relative_to(candidate)) for p in candidate.rglob('*') if p.is_file()} and allowed<=set(files) and rel+'/index.html' in files,'Manifest mismatch')
    for f in files:
        require(f in allowed or re.fullmatch(re.escape(rel)+r'/(?:index\.html|[\w-]+\.(?:png|jpg|jpeg|webp|svg))',f),'Unexpected path')
        require(not (candidate/f).is_symlink() and (f in allowed or not Path(f).exists()),'Unsafe path')
    page=BeautifulSoup((candidate/rel/'index.html').read_text(),'html.parser')
    require(page.h1 and page.h1.get_text(strip=True)==article['title'] and page.find('link',rel='canonical')['href']==url and not any('noindex' in m.get('content','').lower() for m in page.find_all('meta',attrs={'name':'robots'})),'HTML gate')
    report={'url':url,'score':score,'source_run':run,'status':'prepared'}
    def save(): (base/'pilot-result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    save()
    for f in files:
        p=Path(f); p.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(candidate/f,p)
    git('add','--',*files); git('diff','--cached','--check'); git('config','user.name','LaFS Journal'); git('config','user.email','actions@users.noreply.github.com'); git('commit','-m','Publish reviewed LaFS Journal pilot'); report['commit']=git('rev-parse','HEAD'); report['status']='push_pending'; save(); git('push','origin','HEAD:main'); report['status']='pushed_unverified'; save()
    for _ in range(30):
        try:
            with urlopen(Request(url+'?verify='+os.environ['GITHUB_RUN_ID'],headers={'Cache-Control':'no-cache'}),timeout=10) as response:
                live=BeautifulSoup(response.read(),'html.parser')
            if live.h1 and live.h1.get_text(strip=True)==article['title'] and live.find('link',rel='canonical')['href']==url and not any('noindex' in m.get('content','').lower() for m in live.find_all('meta',attrs={'name':'robots'})): break
        except Exception as exc: print(type(exc).__name__)
        time.sleep(15)
    else: raise RuntimeError('Push completed; live verification failed. Do not rerun blindly.')
    report['status']='live_verified'; save(); record_published(run,url,article['title']); report['status']='published'; save()

if __name__=='__main__': main()
