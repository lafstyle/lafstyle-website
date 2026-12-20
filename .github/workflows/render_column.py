import argparse, json, re, shutil, hashlib, html
from pathlib import Path
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw, ImageFont
import markdown
import bleach
from bs4 import BeautifulSoup

p=argparse.ArgumentParser(); p.add_argument('--article',default='article.json'); p.add_argument('--report',default='quality-report.json'); p.add_argument('--output',default='journal-preview'); args=p.parse_args()
root=Path.cwd(); out=Path(args.output)
a=json.loads(Path(args.article).read_text()); report=json.loads(Path(args.report).read_text())
if report.get('automatic_checks_passed') is not True or report.get('title')!=a['title']: raise SystemExit('Quality gate not passed')
for k in ('title','description','category','body'):
    if not isinstance(a.get(k),str) or not a[k].strip(): raise ValueError(k)
if not 2000<=len(re.sub(r'\s+','',a['body']))<=3500: raise ValueError('Length')
research=json.loads(Path('research.json').read_text()); allowed={x['url'] for x in research['articles']}
if any(u not in allowed or not u.startswith('https://') for u in a.get('sources',[])): raise ValueError('Source')
slug='journal-'+hashlib.sha256(a['title'].encode()).hexdigest()[:12]; url='https://lafstyle.jp/column/'+slug+'/'
if (root/'column'/slug).exists(): raise ValueError('Duplicate slug')
if out.exists(): raise ValueError('Output already exists')
for name in ('index.html','column/index.html','sitemap.xml','llms.txt','favicon.png','ogp.png'):
    dest=out/name; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(root/name,dest)
shutil.copytree(root/'assets',out/'assets'); shutil.copytree(root/'column',out/'column',dirs_exist_ok=True)
for name in ('works','privacy'): shutil.copytree(root/name,out/name)
folder=out/'column'/slug; folder.mkdir()
font='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'; im=Image.new('RGB',(1200,630),'#fff4df'); d=ImageDraw.Draw(im)
d.ellipse((850,-220,1500,430),fill='#ffcb69'); d.ellipse((920,300,1420,800),fill='#f49a32'); d.rectangle((0,0,18,630),fill='#e78322')
f=ImageFont.truetype(font,48); small=ImageFont.truetype(font,28); d.text((70,55),'LaFS JOURNAL',font=small,fill='#a44700'); d.text((70,110),a['category'][:25],font=small,fill='#76543a')
lines=[]; line=''
for c in a['title']:
    if d.textlength(line+c,font=f)>950: lines.append(line); line=c
    else: line+=c
lines.append(line)
if len(lines)>6: raise ValueError('Title too long for cover')
for i,line in enumerate(lines): d.text((70,175+i*61),line,font=f,fill='#24211e')
d.text((70,565),'lafstyle.jp',font=small,fill='#76543a'); im.save(folder/'cover.png',optimize=True)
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
if a.get('sources'):
    h=s.new_tag('h2'); h.string='参考情報'; s.article.append(h); ul=s.new_tag('ul')
    for u in a['sources']:
        li=s.new_tag('li'); link=s.new_tag('a',href=u); link.string=next(x['title'] for x in research['articles'] if x['url']==u); li.append(link); ul.append(li)
    s.article.append(ul)
h=s.new_tag('h2'); h.string='関連記事'; s.article.append(h); ul=s.new_tag('ul')
for path in sorted((root/'column').glob('*/index.html'))[:3]:
    old=BeautifulSoup(path.read_text(),'html.parser'); li=s.new_tag('li'); link=s.new_tag('a',href='../'+path.parent.name+'/'); link.string=old.h1.get_text(); li.append(link); ul.append(li)
s.article.append(ul); (folder/'index.html').write_text(str(s))
e=html.escape; card=f'<article><small>{e(a["category"])}</small><h2><a href="{slug}/">{e(a["title"])}</a></h2><p>{e(a["description"])}</p></article>'
path=out/'column/index.html'; text=path.read_text(); path.write_text(text.replace('<h1>コラム</h1>','<h1>コラム</h1>'+card,1))
path=out/'index.html'; text=path.read_text(); marker='<div class="m88-layout">'; start=text.index(marker)+len(marker); end=text.index('<div class="m88-side">',start); feature=f'<a class="m88-feature" href="column/{slug}/"><div class="m88-cover m88-strategy"><img src="column/{slug}/cover.png" alt="" style="width:100%;height:100%;object-fit:cover"></div><div class="m88-caption"><span>{e(a["category"])} / 新着記事</span><h3>{e(a["title"])}</h3><p>{e(a["description"])}</p><b aria-hidden="true">↗</b></div></a>'; path.write_text(text[:start]+feature+text[end:])
path=out/'sitemap.xml'; path.write_text(path.read_text().replace('</urlset>',f'  <url><loc>{url}</loc></url>\n</urlset>')); path=out/'llms.txt'; path.write_text(path.read_text()+f'\n- [{a["title"]}]({url}): {a["description"]}\n')
# Disable analytics on all preview HTML and prevent indexing if accidentally hosted.
for path in out.rglob('*.html'):
    text=path.read_text(); text=re.sub(r'<!-- LaFS GA4 -->.*?<!-- /LaFS GA4 -->','',text,flags=re.S); text=re.sub(r'<!-- LaFS Microsoft Clarity -->.*?<!-- /LaFS Microsoft Clarity -->','',text,flags=re.S); text=re.sub(r'<meta\s+name="robots"[^>]*>','',text,flags=re.I); text=text.replace('</head>','<meta name="robots" content="noindex, nofollow"></head>',1); path.write_text(text)
(out/'robots.txt').write_text('User-agent: *\nDisallow: /\n'); print('Preview created:',folder)
