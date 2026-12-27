from journal_cta import validate_diagnosis_cta
from journal_design import decorate, card as design_card, category as design_category, copy_for
"""Offline publication candidate builder. Never writes to the source or pushes Git."""
import argparse, hashlib, html, json, re, shutil
from pathlib import Path
from datetime import datetime, timedelta, timezone
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET

def home_cover(category, copy):
    cat=design_category(category)
    palettes={'戦略':('#392c20','linear-gradient(135deg,#fff5e4 35%,#fff1d7 52%,#e9aa55 73%,#f9e3c2 92%)'),'SNS':('#233b4b','linear-gradient(135deg,#f0f8fc 35%,#dcecf5 65%,#8ab6d0)'), '採用':('#293d27','linear-gradient(135deg,#f5f8ef 35%,#e0ebd8 65%,#a0ba91)')}
    ink,art=palettes[cat]; e=html.escape
    return f'<div class="m88-cover m88-unified" style="--home-art:{art};--home-ink:{ink}"><span class="m88-brand">LaFS JOURNAL / {e(cat)}</span><strong class="m88-copy">{e(copy)}</strong><small>lafstyle.jp</small></div>'

def build(root, preview, review, output, approved=False):
    a=json.loads((review/'article.json').read_text()); r=json.loads((review/'quality-report.json').read_text())
    if r['history'][-1].get('issues') or r.get('automatic_checks_passed') is not True or r['title']!=a['title'] or r['history'][-1]['score']<90: raise ValueError('Quality gate')
    if approved and (r.get('statistics_test') is not False or r.get('article_type') not in ('stock','flow') or r.get('human_review_required') is not True): raise ValueError('Not an eligible reviewed production article')
    slug='journal-'+hashlib.sha256(a['title'].encode()).hexdigest()[:12]; rel='column/'+slug; url='https://lafstyle.jp/'+rel+'/'
    if (root/rel).exists() or output.exists(): raise ValueError('Existing destination')
    s=BeautifulSoup((preview/rel/'index.html').read_text(),'html.parser')
    if len(s.find_all('h1'))!=1 or s.h1.get_text(strip=True)!=a['title'] or s.find('link',rel='canonical')['href']!=url: raise ValueError('Article mismatch')
    if not (preview/rel/'cover.png').is_file(): raise ValueError('Missing cover')
    output.mkdir(); shutil.copytree(preview/rel,output/rel)
    # Candidate remains noindex: no publication permission is granted by this tool.
    for m in s.find_all('meta',attrs={'name':'robots'}): m.decompose()
    s.head.append(s.new_tag('meta',attrs={'name':'robots','content':'noindex, nofollow'}))
    # Analytics are intentionally not activated in the private candidate.
    original=BeautifulSoup((root/'index.html').read_text(),'html.parser')
    analytics=[str(t) for t in original.find_all('script') if 'googletagmanager.com/gtag/js' in t.get('src','') or "gtag('config'" in t.get_text() or 'clarity.ms/tag/' in t.get_text()]
    if len(analytics)!=3: raise ValueError('Analytics configuration mismatch')
    if approved:
        for m in s.find_all('meta',attrs={'name':'robots'}): m.decompose()
        s.head.append(s.new_tag('meta',attrs={'name':'robots','content':'index, follow'}))
        for script in analytics:
            s.head.append(BeautifulSoup(script,'html.parser').script)
        now=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
        for tag in s.find_all('script',type='application/ld+json'):
            data=json.loads(tag.string or tag.get_text())
            if data.get('@type')=='Article':
                data.update(datePublished=now,dateModified=now)
                tag.string=json.dumps(data,ensure_ascii=False).replace('<','\\u003c')
        date_tag=s.new_tag('p', attrs={'class':'journal-publication-date'}); date_tag.string='公開日：'+now[:10]; s.h1.insert_after(date_tag)
        for meta in s.select('p.journal-meta'):
            meta.clear()
            meta.append('執筆：LaFS 編集部（AI生成）')
        for t in s.find_all(string=lambda x: x and '確認用' in x):
            if t.parent.name not in ('script','style'): t.replace_with(str(t).replace('確認用',''))
    decorate(s, root, a, slug)
    validate_diagnosis_cta(s, root, approved)
    (output/rel/'index.html').write_text(str(s))
    e=html.escape; title=e(a['title']); desc=e(a['description']); cat=e(a['category'])
    card=design_card(a,slug,now[:10] if approved else None)
    text=(root/'column/index.html').read_text(); marker='<h1>コラム</h1>'
    if text.count(marker)!=1: raise ValueError('Column marker')
    (output/'column/index.html').write_text(text.replace(marker,marker+card,1))
    text=(root/'index.html').read_text(); marker='<div class="m88-layout">'
    if text.count(marker)!=1: raise ValueError('Home marker')
    start=text.index(marker)+len(marker); end=text.index('<div class="m88-side">',start)
    feature=f'<a class="m88-feature" href="{rel}/">{home_cover(a["category"],copy_for(a["title"]))}<div class="m88-caption"><span>{cat} / 新着記事</span><h3>{title}</h3><p>{desc}</p><b aria-hidden="true">↗</b></div></a>'
    (output/'index.html').write_text(text[:start]+feature+text[end:])
    text=(root/'sitemap.xml').read_text(); ET.fromstring(text)
    if url in text or text.count('</urlset>')!=1: raise ValueError('Sitemap duplicate or marker')
    text=text.replace('</urlset>',f'  <url><loc>{url}</loc></url>\n</urlset>'); ET.fromstring(text); (output/'sitemap.xml').write_text(text)
    (output/'llms.txt').write_text((root/'llms.txt').read_text()+f'\n- [{a["title"]}]({url}): {a["description"]}\n')
    result={'analytics_scripts_detected':len(analytics),'candidate_only':True,'publication_allowed':False,'approved_candidate':approved,'statistics_test':r.get('statistics_test'),'human_review_required':r.get('human_review_required'),'url':url,'files':sorted(str(p.relative_to(output)) for p in output.rglob('*') if p.is_file())}
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('root','preview','review','output'): p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--approved',action='store_true',help='Prepare indexable candidate after explicit human review; never deploys')
    args=p.parse_args(); print(json.dumps(build(args.root,args.preview,args.review,args.output,args.approved),ensure_ascii=False,indent=2))
