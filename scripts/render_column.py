from journal_design import decorate, card as design_card
import argparse, json, re, shutil, hashlib, html
import urllib.request, urllib.parse, io
from pathlib import Path
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw, ImageFont
import markdown
import bleach
from bs4 import BeautifulSoup

def chart_valid(chart, body):
    if chart is None:
        return True
    if not isinstance(chart, dict):
        return False
    labels, values = chart.get("labels"), chart.get("values")
    unit, heading = chart.get("unit"), chart.get("heading")
    if not isinstance(labels, list) or not isinstance(values, list) or not 2 <= len(labels) == len(values) <= 6:
        return False
    if not all(isinstance(x, str) and x.strip() for x in labels) or len(set(labels)) != len(labels):
        return False
    if not isinstance(unit, str) or not unit.strip() or not isinstance(heading, str):
        return False
    if not all(type(v) in (int, float) and 0 <= v < 1e12 for v in values) or max(values) <= 0:
        return False
    sections = re.split(r"(?m)^## +", body)
    section = next((x.partition("\n")[2] for x in sections[1:] if x.partition("\n")[0].strip() == heading), "")
    if not any(x in section for x in ("仮定", "仮想", "架空")):
        return False
    for label, value in zip(labels, values):
        number = format(value, ".12g")
        pattern = r"(?m)^\s*(?:[-*]\s+)?" + re.escape(label) + r"\s*[:：]\s*" + re.escape(number) + r"(?:\.0+)?\s*" + re.escape(unit) + r"\s*$"
        if not re.search(pattern, section.replace(",", "")):
            return False
    return True

def verified_statistics_url(stats):
    if not isinstance(stats, dict) or stats.get("status") != "available":
        return None
    indicator = stats.get("indicator")
    if indicator not in ("IT.NET.USER.ZS", "SL.UEM.TOTL.ZS"):
        return None
    expected = f"https://data.worldbank.org/indicator/{indicator}?locations=JP"
    rows = stats.get("rows")
    if stats.get("url") != expected or not isinstance(rows, list) or not 2 <= len(rows) <= 5:
        return None
    if not all(isinstance(row, (list, tuple)) and len(row) == 2 and type(row[0]) is int and type(row[1]) in (int, float) and 0 <= row[1] <= 100 for row in rows):
        return None
    return expected

p=argparse.ArgumentParser(); p.add_argument('--article',default='article.json'); p.add_argument('--report',default='quality-report.json'); p.add_argument('--output',default='journal-preview'); p.add_argument('--no-external-photos',action='store_true'); args=p.parse_args()
root=Path.cwd(); out=Path(args.output)
a=json.loads(Path(args.article).read_text()); report=json.loads(Path(args.report).read_text())
if report.get('automatic_checks_passed') is not True or report.get('title')!=a['title']: raise SystemExit('Quality gate not passed')
for k in ('title','description','category','body'):
    if not isinstance(a.get(k),str) or not a[k].strip(): raise ValueError(k)
article_type = report.get('article_type', 'stock')
if article_type not in ('stock', 'flow'):
    raise ValueError('Invalid article type')
minimum_length = 1800 if article_type == 'flow' else 2000
body_length = len(re.sub(r'\s+', '', a['body']))
if not minimum_length <= body_length <= 3500:
    raise ValueError(f'Length: {article_type}, {body_length}, expected {minimum_length}-3500')
research=json.loads(Path('research.json').read_text()); allowed={x['url'] for x in research['articles']}
stats_url=verified_statistics_url(research.get('official_statistics'))
if stats_url: allowed.add(stats_url)
if any(u not in allowed or not u.startswith('https://') for u in a.get('sources',[])): raise ValueError('Source')
slug='journal-'+hashlib.sha256(a['title'].encode()).hexdigest()[:12]; url='https://lafstyle.jp/column/'+slug+'/'
if (root/'column'/slug).exists(): raise ValueError('Duplicate slug')
if out.exists(): raise ValueError('Output already exists')
for name in ('index.html','column/index.html','sitemap.xml','llms.txt','favicon.png','ogp.png'):
    dest=out/name; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(root/name,dest)
shutil.copytree(root/'assets',out/'assets'); shutil.copytree(root/'column',out/'column',dirs_exist_ok=True)
for name in ('works','privacy'): shutil.copytree(root/name,out/name)
folder=out/'column'/slug; folder.mkdir()
font='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
def cover_image(title, category, destination):
    im=Image.new('RGB',(1200,630),'#fff4df'); d=ImageDraw.Draw(im)
    palette=['#e78322','#d99a45','#b96b36','#e4b24c']
    accent=palette[int(hashlib.sha256(category.encode()).hexdigest(),16)%len(palette)]
    d.rectangle((0,0,18,630),fill=accent)
    d.ellipse((930,-220,1450,270),fill='#ffd17b'); d.ellipse((1030,350,1510,850),fill=accent)
    small=ImageFont.truetype(font,28); f=ImageFont.truetype(font,49)
    d.text((70,55),'LaFS JOURNAL',font=small,fill='#a44700'); d.text((70,110),category[:25],font=small,fill='#76543a')
    # Prefer a supplied short copy; otherwise use a complete title clause, not a truncated word.
    clauses=[x.strip() for x in re.split(r'[｜：:。！？—\n]',title) if x.strip()]
    copy=next((x for x in clauses if 5<=len(x)<=32),None) or category+'の実践ガイド'
    if title=='日本のインターネット利用動向とデジタル集客の最適化：AI時代の戦略的アプローチ': copy='データから読み解く、\nこれからの集客戦略。'
    lines=copy.splitlines()
    while max(d.textlength(x,font=f) for x in lines)>840 and f.size>22: f=ImageFont.truetype(font,f.size-1)
    for i,line in enumerate(lines): d.text((70,245+i*80),line,font=f,fill='#24211e')
    d.text((70,565),'lafstyle.jp',font=small,fill='#76543a'); im.save(destination,optimize=True)
cover_image(a['title'],a['category'],folder/'cover.png')
s=BeautifulSoup((root/'column/strategy/index.html').read_text(),'html.parser'); s.title.string=a['title']+'｜LaFS'
for key,val in {'description':a['description'],'robots':'noindex, follow'}.items(): s.find('meta',attrs={'name':key})['content']=val
for key,val in {'og:title':s.title.string,'og:description':a['description'],'og:url':url,'og:image':url+'cover.png','og:image:alt':a['title']}.items(): s.find('meta',property=key)['content']=val
s.find('link',rel='canonical')['href']=url
schema={'@context':'https://schema.org','@type':'Article','headline':a['title'],'description':a['description'],'url':url,'mainEntityOfPage':url,'image':url+'cover.png','inLanguage':'ja','author':{'@type':'Organization','name':'LaFS','url':'https://lafstyle.jp/'},'publisher':{'@type':'Organization','name':'LaFS','url':'https://lafstyle.jp/'}}
s.find('script',type='application/ld+json').string=json.dumps(schema,ensure_ascii=False).replace('<','\\u003c')
# Preview must not send analytics events.
for script in list(s.find_all('script')):
    if script.get('type')!='application/ld+json': script.decompose()
s.find('small').string=a['category']; s.h1.string=a['title']; body=bleach.clean(markdown.markdown(a['body'],extensions=['tables','sane_lists']),tags=['p','h2','h3','h4','ul','ol','li','strong','em','blockquote','table','thead','tbody','tr','th','td','code','pre','hr'],attributes={},strip=True)
s.article.clear(); s.article.append(BeautifulSoup(body,'html.parser')); cover=s.new_tag('img',src='cover.png',alt=a['title'],width='1200',height='630'); cover['style']='width:100%;height:auto;border-radius:16px'; s.h1.insert_after(cover)
# Article visuals: native HTML, no external assets or scripts.
style=s.new_tag('style'); style.string="""
.journal-visual{margin:2rem 0;padding:1.2rem;border:1px solid #ecd8bc;border-radius:16px;background:#fff9ef;color:#302820;overflow-wrap:anywhere}.journal-visual ol{padding-left:1.5em}.journal-visual li{margin:.7em 0}.journal-visual figcaption{font-weight:700;margin-bottom:1em}.journal-bar{height:14px;background:#e69a37;border-radius:5px;min-width:0}.journal-chart-row{margin:1em 0}.journal-toc a{color:#854700}.journal-visual a{overflow-wrap:anywhere}

main{max-width:860px;padding:42px 24px 64px}main h1{font-size:clamp(27px,4vw,39px);line-height:1.4;overflow-wrap:anywhere;margin:24px 0}main>small{display:inline-block;margin-top:24px;color:#854700;font-weight:700}article{font-size:17px;line-height:1.95}article h2{font-size:clamp(20px,3vw,25px);line-height:1.5;border-left:4px solid #df9029;padding-left:14px;margin:42px 0 18px}article p{margin:0 0 1.3em}article table{display:block;overflow-x:auto;max-width:100%;border-collapse:collapse}article td,article th{padding:10px;border:1px solid #e4d3bd}figure{margin-inline:0}.journal-meta{font-size:13px;color:#76543a;margin:0 0 20px}.journal-related{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;padding:0;list-style:none}.journal-related a{display:block;height:100%;box-sizing:border-box;padding:16px;border:1px solid #e5d2b9;border-radius:12px;background:#fffdf8;text-decoration:none;font-weight:650;overflow-wrap:anywhere}.journal-related a:hover{text-decoration:underline}.journal-cta{padding:28px;background:#fff0d8;border-radius:16px;margin-top:36px}.journal-cta a{display:inline-block;background:#994900;color:white;padding:12px 22px;border-radius:8px;text-decoration:none;font-weight:bold}.journal-cta h2{margin:0 0 12px;font-size:24px}.journal-line{width:100%;height:auto;display:block}.journal-visual{margin-inline:0}.journal-visual p{font-size:14px}.journal-related img{width:100%;height:auto;aspect-ratio:1200/630;object-fit:cover;border-radius:8px;display:block;margin-bottom:12px}.journal-related a small{display:block;margin-top:10px}@media(max-width:600px){main{padding:24px 18px 40px}article{font-size:16px}.journal-related{grid-template-columns:1fr}.journal-cta{padding:20px}.journal-visual{padding:12px}}
"""; s.head.append(style)
meta=s.new_tag('p',attrs={'class':'journal-meta'}); meta.string='執筆：LaFS 編集部（AI生成・確認用） | プレビュー作成日：'+datetime.now(timezone(timedelta(hours=9))).strftime('%Y年%m月%d日'); s.h1.insert_after(meta)
headings=list(s.article.find_all('h2'))
def panel(title, cls='journal-visual'):
    f=s.new_tag('figure'); f['class']=cls; cap=s.new_tag('figcaption'); cap.string=title; f.append(cap); return f
summary=panel('この記事で分かること'); ul=s.new_tag('ul')
for item in a.get('takeaways',[]):
    li=s.new_tag('li'); li.string=item; ul.append(li)
summary.append(ul)
if a.get('takeaways'): s.article.insert(0,summary)
toc=panel('目次','journal-visual journal-toc'); ol=s.new_tag('ol')
for i,h in enumerate(headings):
    h['id']='section-'+str(i+1); li=s.new_tag('li'); link=s.new_tag('a',href='#'+h['id']); link.string=h.get_text(); li.append(link); ol.append(li)
toc.append(ol); s.article.insert(1 if a.get('takeaways') else 0,toc)
def after_section(heading, element):
    h=next((h for h in headings if h.get_text()==heading),None)
    if h is None: return
    end=h
    for sibling in h.next_siblings:
        if getattr(sibling,'name',None)=='h2': break
        end=sibling
    end.insert_after(element)
for v in a.get('visuals',[]):
    f=panel(v['title']); ol=s.new_tag('ol')
    for step in v['steps']:
        li=s.new_tag('li'); li.string=step; ol.append(li)
    f.append(ol); after_section(v['heading'],f)
# Only display clearly labelled hypothetical numbers already present in the body.
c=a.get('chart')
if isinstance(c,dict):
    if not chart_valid(c, a['body']): raise ValueError('Chart does not match article')
    vals=c.get('values',[]); labels=c.get('labels',[])
    if chart_valid(c, a["body"]):
        f=panel(str(c.get('title','数値例'))); note=s.new_tag('p'); note.string='説明用の仮定値（実績・統計ではありません）'; f.append(note)
        for label,v in zip(labels,vals):
            row=s.new_tag('div'); row['class']='journal-chart-row'; t=s.new_tag('p'); t.string=f"{label}: {v:,} {c.get('unit','')}"; row.append(t); bar=s.new_tag('div'); bar['class']='journal-bar'; bar['style']=f'width:{v/max(vals)*100:.2f}%'; row.append(bar); f.append(row)
        after_section(c.get('heading'),f)
# Optional external evidence and licensed imagery. Fail closed, not the article.
def fetch(url, limit=4000000):
    req=urllib.request.Request(url,headers={'User-Agent':'LaFS-Journal/1.0 (https://lafstyle.jp/)'})
    with urllib.request.urlopen(req,timeout=20) as response:
        data=response.read(limit+1)
    if len(data)>limit: raise ValueError('Resource too large')
    return data

def get_json(url):
    return json.loads(fetch(url))

def photo_eligible(title, meta, query):
    # Require contemporary creation date and topical metadata; unknown dates fail closed.
    date = BeautifulSoup(meta.get('DateTimeOriginal', {}).get('value', ''), 'html.parser').get_text(' ', strip=True)
    match = re.match(r'^(20[12][0-9])(?:[-/]|$)', date)
    if not match or not 2015 <= int(match.group(1)) <= datetime.now(timezone.utc).year:
        return False
    text = BeautifulSoup(' '.join([title] + [meta.get(k, {}).get('value', '') for k in ('ImageDescription','Categories','ObjectName')]), 'html.parser').get_text(' ', strip=True).lower()
    if re.search(r'\b(war|wartime|military|archive|historical|propaganda|poster|recruitment poster)\b', text):
        return False
    terms = [x for x in query.lower().split() if len(x)>2]
    return sum(bool(re.search(r'\b'+re.escape(x)+r's?\b',text)) for x in terms) >= 2

history_path = Path('journal-history.json')
history = json.loads(history_path.read_text()) if history_path.exists() else {}
used_photos = {x.get('photo_source') for k in ('generated','published') for x in history.get(k, []) if x.get('photo_source')}
photo_topics=[('採用','office job interview'),('広告','marketing team meeting'),('SNS','social media smartphone'),('顧客','business customer meeting'),('見込み客','business meeting'),('ナーチャリング','business meeting'),('マーケティング','business meeting'),('分析','business data analysis'),('ブランド','design studio meeting'),('Web','website design office'),('価格','business planning meeting'),('コンテンツ','content production office')]
query=next((q for word,q in photo_topics if word.lower() in (a['title']+' '+a['category']).lower()),None)
media_report = {"photo_query": query, "photo_status": "not applicable", "statistics_status": "not applicable", "media_version": "STEP36E", "photo_rejections": {}}
if args.no_external_photos:
    media_report['photo_status']='disabled for repaired preview'
elif query and headings:
    media_report["photo_status"] = "no eligible result"
    try:
        params={'action':'query','generator':'search','gsrsearch':query+' filetype:bitmap','gsrnamespace':6,'gsrlimit':12,'prop':'imageinfo','iiprop':'url|extmetadata|mime','iiurlwidth':1000,'format':'json'}
        result=get_json('https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(params))
        for page in result.get('query',{}).get('pages',{}).values():
            try:
                info=page['imageinfo'][0]; meta=info['extmetadata']
                if not photo_eligible(page['title'], meta, query):
                    media_report['photo_rejections']['date_or_relevance'] = media_report['photo_rejections'].get('date_or_relevance',0)+1
                    continue
                license_name=meta.get('LicenseShortName',{}).get('value','')
                if license_name not in ('CC0','Public domain','CC BY 4.0','CC BY 3.0'): continue
                if info.get('mime') not in ('image/jpeg','image/png'): continue
                if meta.get('Restrictions',{}).get('value','').strip(): continue
                if meta.get('AttributionRequired',{}).get('value','').lower()=='true' and not license_name.startswith('CC BY'): continue
                src=info['thumburl']; source=info['descriptionurl']
                if source in used_photos:
                    media_report['photo_rejections']['previously_used'] = media_report['photo_rejections'].get('previously_used',0)+1
                    continue
                if urllib.parse.urlparse(src).hostname!='upload.wikimedia.org' or urllib.parse.urlparse(source).hostname!='commons.wikimedia.org': continue
                artist=BeautifulSoup(meta.get('Artist',{}).get('value',''),'html.parser').get_text(' ',strip=True)
                license_url=meta.get('LicenseUrl',{}).get('value','')
                if license_name.startswith('CC BY') and (not artist or urllib.parse.urlparse(license_url).hostname!='creativecommons.org' or not license_url.startswith('https://')): continue
                image=Image.open(io.BytesIO(fetch(src))); image.load(); image=image.convert('RGB'); image.thumbnail((1000,750))
                if image.width<500: continue
                image.save(folder/'article-photo.webp',quality=82)
                f=panel('参考イメージ'); img=s.new_tag('img',src='article-photo.webp',alt='記事テーマに関連する参考写真',loading='lazy',width=str(image.width),height=str(image.height)); img['style']='width:100%;height:auto;border-radius:10px'; f.append(img)
                credit=s.new_tag('p'); credit.string=(artist or '作者情報は出典参照')+' / '+license_name+' / サイズ変更・WebP変換 '; link=s.new_tag('a',href=source); link.string=page['title']; credit.append(link)
                if license_url.startswith('https://creativecommons.org/'):
                    link=s.new_tag('a',href=license_url); link.string=' ライセンス'; credit.append(link)
                f.append(credit); after_section(headings[0].get_text(),f); media_report['photo_status']='candidate added; human review required'; media_report['photo_source']=source; print('Licensed photo added:',page['title']); break
            except Exception as exc: print('Photo candidate omitted:',type(exc).__name__)
        else: print('No eligible photo')
    except Exception as exc: media_report['photo_status']=str(type(exc).__name__); print('Photo unavailable:',type(exc).__name__)

# Render only the pre-generation source data; never invent observations.
try:
    stats=json.loads(Path('research.json').read_text(encoding='utf-8')).get('official_statistics', {})
    media_report['statistics_status']=stats.get('status','not applicable')
    if headings and stats.get('status')=='available':
        indicator=stats['indicator']; rows=stats['rows']
        if indicator not in ('IT.NET.USER.ZS','SL.UEM.TOTL.ZS') or stats['url'] != f'https://data.worldbank.org/indicator/{indicator}?locations=JP' or not 2<=len(rows)<=5 or not all(type(y) is int and type(v) in (int,float) and 0<=v<=100 for y,v in rows): raise ValueError('Invalid statistics')
        f=panel('参考統計：'+stats['title'])
        note=s.new_tag('p'); note.string='対象：'+stats['population']+'。単位：%。施策の成果や因果関係を示すものではありません。'; f.append(note)
        rows=sorted(rows)
        svg=s.new_tag('svg',attrs={'viewBox':'0 0 360 200','class':'journal-line','role':'img','aria-label':stats['title']+' '+', '.join(f'{y}: {v:.1f}%' for y,v in rows)})
        for tick in (0,25,50,75,100):
            yy=160-tick*1.3
            svg.append(s.new_tag('line',attrs={'x1':'38','x2':'348','y1':str(yy),'y2':str(yy),'stroke':'#e5d4be'}))
            label=s.new_tag('text',attrs={'x':'32','y':str(yy+4),'text-anchor':'end','font-size':'10','fill':'#76543a'}); label.string=str(tick)+'%'; svg.append(label)
        points=[(58+i*276/(len(rows)-1),160-v*1.3) for i,(y,v) in enumerate(rows)]
        svg.append(s.new_tag('polyline',attrs={'points':' '.join(f'{x:.2f},{y:.2f}' for x,y in points),'fill':'none','stroke':'#b66b13','stroke-width':'2.5'}))
        for (year,value),(x,y) in zip(rows,points):
            svg.append(s.new_tag('circle',attrs={'cx':str(x),'cy':str(y),'r':'3.5','fill':'#b66b13'}))
            for yy,txt in ((y-9,f'{value:.1f}%'),(180,str(year))):
                label=s.new_tag('text',attrs={'x':str(x),'y':str(yy),'text-anchor':'middle','font-size':'10','fill':'#302820'}); label.string=txt; svg.append(label)
        f.append(svg)
        note=s.new_tag('p'); note.string='出典：'+stats['provider']+'、取得日 '+stats['retrieved']+'。小数第1位に丸めて表示。 '; link=s.new_tag('a',href=stats['url']); link.string='元データ'; note.append(link); f.append(note); after_section(headings[0].get_text(),f)
        media_report.update(statistics_status='added',statistics_source=stats['url'],statistics_values=rows)
except Exception as exc:
    media_report['statistics_status']=type(exc).__name__
(out/'media-report.json').write_text(json.dumps(media_report,ensure_ascii=False,indent=2),encoding='utf-8')

if a.get('sources'):
    h=s.new_tag('h2'); h.string='参考情報'; s.article.append(h); ul=s.new_tag('ul')
    for u in a['sources']:
        if stats_url and u == stats_url:
            source_title = research['official_statistics']['title'] + ' (World Bank)'
        else:
            source_title = next((x['title'] for x in research['articles'] if x['url'] == u), None)
        if not source_title:
            raise ValueError('Missing verified source title')
        li=s.new_tag('li'); link=s.new_tag('a',href=u); link.string=source_title; li.append(link); ul.append(li)
    s.article.append(ul)
h=s.new_tag('h2'); h.string='関連記事'; s.article.append(h); ul=s.new_tag('ul',attrs={'class':'journal-related'})
for path in sorted((root/'column').glob('*/index.html'))[:3]:
    old=BeautifulSoup(path.read_text(),'html.parser'); li=s.new_tag('li'); link=s.new_tag('a',href='../'+path.parent.name+'/'); title=old.h1.get_text(); category=old.find('small').get_text() if old.find('small') else 'コラム'
    if (path.parent/'cover.png').is_file(): src='../'+path.parent.name+'/cover.png'
    else:
        src='related-'+hashlib.sha256(path.parent.name.encode()).hexdigest()[:12]+'.png'; cover_image(title,category,folder/src)
    link.append(s.new_tag('img',src=src,alt='',loading='lazy',width='1200',height='630')); link.append(title); li.append(link); ul.append(li)
s.article.append(ul)
cta=s.new_tag('section',attrs={'class':'journal-cta'}); h=s.new_tag('h2'); h.string='ともに進み、事業の可能性を超えていく。'; cta.append(h)
p=s.new_tag('p'); p.string='マーケティング戦略から実行・改善まで。貴社の課題に合わせた伴走支援を行います。'; cta.append(p)
link=s.new_tag('a',href='../../#contact'); link.string='無料で相談する →'; cta.append(link)
p=s.new_tag('p'); p.string='初回ヒアリング無料・全国対応'; cta.append(p)
old_cta=s.main.find('a',href='../../#contact');
if old_cta: old_cta.parent.replace_with(cta)
else: s.main.append(cta)
decorate(s, root, a, slug)
(folder/'index.html').write_text(str(s))
e=html.escape; card=design_card(a,slug)
path=out/'column/index.html'; text=path.read_text(); path.write_text(text.replace('<h1>コラム</h1>','<h1>コラム</h1>'+card,1))
path=out/'index.html'; text=path.read_text(); marker='<div class="m88-layout">'; start=text.index(marker)+len(marker); end=text.index('<div class="m88-side">',start); feature=f'<a class="m88-feature" href="column/{slug}/"><div class="m88-cover m88-strategy"><img src="column/{slug}/cover.png" alt="" style="width:100%;height:100%;object-fit:cover"></div><div class="m88-caption"><span>{e(a["category"])} / 新着記事</span><h3>{e(a["title"])}</h3><p>{e(a["description"])}</p><b aria-hidden="true">↗</b></div></a>'; path.write_text(text[:start]+feature+text[end:])
path=out/'sitemap.xml'; path.write_text(path.read_text().replace('</urlset>',f'  <url><loc>{url}</loc></url>\n</urlset>')); path=out/'llms.txt'; path.write_text(path.read_text()+f'\n- [{a["title"]}]({url}): {a["description"]}\n')
# Disable analytics on all preview HTML and prevent indexing if accidentally hosted.
for path in out.rglob('*.html'):
    text=path.read_text(); text=re.sub(r'<!-- LaFS GA4 -->.*?<!-- /LaFS GA4 -->','',text,flags=re.S); text=re.sub(r'<!-- LaFS Microsoft Clarity -->.*?<!-- /LaFS Microsoft Clarity -->','',text,flags=re.S); text=re.sub(r'<meta\s+name="robots"[^>]*>','',text,flags=re.I); text=text.replace('</head>','<meta name="robots" content="noindex, nofollow"></head>',1); # Also remove unmarked tracking scripts from manually published articles copied into a preview.
    page=BeautifulSoup(text,'html.parser')
    for script in list(page.find_all('script')):
        src=script.get('src',''); body=script.get_text()
        if ('googletagmanager.com/gtag/js' in src or "gtag('config'" in body or "gtag(\"config\"" in body or 'clarity.ms/tag/' in body or script.get('id')=='lafs-journal-diagnosis-tracking'):
            script.decompose()
    path.write_text(str(page))
(out/'robots.txt').write_text('User-agent: *\nDisallow: /\n'); print('Preview created:',folder)
