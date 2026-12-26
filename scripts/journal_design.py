import re, json, html
from bs4 import BeautifulSoup
from journal_cta import add_diagnosis_cta

def category(value):
    if re.search(r'SNS|Instagram|Facebook|TikTok|YouTube|ソーシャル',value,re.I): return 'SNS'
    if re.search(r'採用|人事|求人',value): return '採用'
    return '戦略'

def copy_for(title):
    parts=[x.strip() for x in re.split(r'[：:｜。！？]',title) if x.strip()]
    return next((x for x in parts if 5<=len(x)<=30), title)

def card(a,slug,date=None):
    e=html.escape; cat=category(a['category']); copy=copy_for(a['title'])
    published=f' data-published="{e(date)}"' if date else ''
    return f'<article data-category="{cat}" data-cover-copy="{e(copy,quote=True)}"{published}><small>{e(a["category"])}</small><h2><a href="{slug}/">{e(a["title"])}</a></h2><p>{e(a["description"])}</p></article>'

CSS=" .lafs-unified-cover{box-sizing:border-box;display:flex;flex-direction:column;justify-content:space-between;aspect-ratio:1.91;min-height:180px;padding:clamp(20px,4vw,42px);gap:12px;border-radius:16px;background:#fff5e4;color:#392c20;overflow:hidden;background-size:cover;background-position:center;margin:20px 0}.lafs-unified-cover .cover-brand{font-size:11px;letter-spacing:.12em;color:var(--cover-ink,#96501e);font-weight:700}.lafs-unified-cover strong{font-size:clamp(24px,4vw,48px);line-height:1.4;white-space:pre-line;letter-spacing:-.025em;overflow-wrap:anywhere}.lafs-unified-cover .cover-footer{display:flex;align-items:center;justify-content:space-between;font-size:10px;color:var(--cover-ink,#96501e)}.lafs-unified-cover .cover-footer:before{content:'';width:36px;height:3px;background:var(--cover-ink,#96501e)}.lafs-unified-cover.related-cover{padding:14px;min-height:110px;margin:0 0 10px;border-radius:8px}.lafs-unified-cover.related-cover strong{font-size:clamp(16px,2vw,22px)}.lafs-unified-cover.related-cover .cover-brand{font-size:9px}@media(max-width:560px){.lafs-unified-cover{padding:20px;min-height:180px}.lafs-unified-cover strong{font-size:24px}.lafs-unified-cover.related-cover{min-height:120px}.lafs-unified-cover.related-cover strong{font-size:18px}}\nmain h1{word-break:normal;overflow-wrap:break-word;line-break:strict;text-wrap:pretty} .lafs-unified-cover:not(.related-cover){aspect-ratio:2.55;min-height:180px;padding:clamp(18px,3vw,32px)} .lafs-unified-cover.related-cover{aspect-ratio:auto;min-height:0;height:auto;gap:10px;padding:14px;overflow:visible}.lafs-unified-cover.related-cover strong{font-size:clamp(16px,1.8vw,22px);line-height:1.4;overflow-wrap:break-word}.journal-related li a{color:#302820}.journal-related li a:hover{color:#96501e}@media(max-width:560px){.lafs-unified-cover:not(.related-cover){aspect-ratio:auto;min-height:170px;padding:18px}.lafs-unified-cover.related-cover{min-height:0}.lafs-unified-cover.related-cover strong{font-size:18px}}\n.journal-cta-branded{display:grid;grid-template-columns:minmax(0,1fr) 120px;align-items:center;gap:24px}.journal-cta-branded .journal-cta-logo{display:block;width:110px;height:auto;max-width:100%;margin:0 auto;object-fit:contain}.journal-cta-copy{min-width:0}.journal-cta-copy p:last-child{margin-bottom:0}@media(max-width:600px){.journal-cta-branded{grid-template-columns:1fr;gap:16px}.journal-cta-branded .journal-cta-logo{grid-row:1;width:76px;margin:0 0 0 auto}}"
ART='function artFor(key,cat){let seed=2166136261;for(const c of key){seed=Math.imul(seed^c.charCodeAt(0),16777619)>>>0}const angle=125+seed%35,x=76+(seed>>>8)%22,y=15+(seed>>>16)%70;const palettes={"戦略":["#fff5e4","#f9e3c2","#e9aa55","#96501e","#392c20"],"SNS":["#f0f8fc","#dcecf5","#8ab6d0","#376680","#233b4b"],"採用":["#f5f8ef","#e0ebd8","#a0ba91","#4d7146","#293d27"]};const [base,mid,accent,ink,fg]=palettes[cat]||palettes["戦略"];let art;if(cat==="SNS"){art=`linear-gradient(90deg,${base} 0%,${base}ed 42%,transparent 85%),radial-gradient(ellipse at ${x}% ${y}%,#ffffffb0 0%,transparent 48%),radial-gradient(ellipse at 105% 110%,${accent} 0%,${mid} 49%,transparent 70%),linear-gradient(${angle}deg,${base},${accent})`;}else if(cat==="採用"){art=`linear-gradient(90deg,${base} 0%,${base}ed 42%,transparent 85%),radial-gradient(ellipse at ${x}% ${y}%,#ffffffdd 0%,transparent 48%),radial-gradient(ellipse at 90% 95%,${accent}bb,transparent 65%),linear-gradient(${angle}deg,${base},${mid} 60%,${accent})`;}else{art=`linear-gradient(90deg,${base} 0%,${base}ed 42%,transparent 85%),linear-gradient(${angle}deg,transparent 40%,#ffffffa0 51%,${accent}70 57%,${mid} 70%,#ffffff90 85%),linear-gradient(135deg,${base},${accent})`;}return {art,base,ink,fg};}\n'

def decorate(s, root, a, slug):
    listing=BeautifulSoup((root/'column/index.html').read_text(),'html.parser')
    meta={}
    for item in listing.select('main > article'):
        link=item.select_one('h2 a'); small=item.select_one('small')
        if not link or not small: continue
        key=link['href']; title=link.get_text(strip=True)
        fixed={'strategy/':'集客の優先順位を\n考える。','sns/':'数字の先にある\n成果へ。','recruit/':'働く人のリアルを\n伝える。','journal-c33e6f436907/':'見込み客との\n関係を育てる。'}
        meta[key]={'cat':category(small.get_text(strip=True)), 'copy':item.get('data-cover-copy') or fixed.get(key) or copy_for(title)}
    key=slug+'/'; meta[key]={'cat':category(a['category']),'copy':copy_for(a['title'])}
    def cover(key, related=False):
        m=meta[key]; node=s.new_tag('div',attrs={'class':'lafs-unified-cover'+(' related-cover' if related else ''),'data-lafs-cover':key})
        for tag,cls,value in [('span','cover-brand','LaFS JOURNAL / '+m['cat']),('strong',None,m['copy']),('span','cover-footer','lafstyle.jp')]:
            child=s.new_tag(tag); child.string=value
            if cls: child['class']=cls
            node.append(child)
        return node
    for node in s.select('.lafs-unified-cover'): node.decompose()
    for node in s.select('main > img[src="cover.png"]'): node.decompose()
    s.h1.insert_after(cover(key))
    for link in s.select('.journal-related a'):
        k=link.get('href','').removeprefix('../').removesuffix('index.html')
        if k in meta:
            for img in link.find_all('img'): img.decompose()
            link.insert(0,cover(k,True))
    cta=s.select_one('.journal-cta')
    if cta and not cta.select_one('.journal-cta-logo'):
        wrap=s.new_tag('div',attrs={'class':'journal-cta-copy'})
        for child in list(cta.contents): wrap.append(child.extract())
        cta.append(wrap); cta['class']=['journal-cta','journal-cta-branded']; cta.append(s.new_tag('img',attrs={'alt':'LaFS','class':'journal-cta-logo','src':'../lafs-logo.webp','width':'144','height':'172','loading':'lazy'}))
    if not (root/'column/lafs-logo.webp').is_file(): raise ValueError('Missing approved logo')
    for node in s.select('#lafs-generated-design,#lafs-generated-art'): node.decompose()
    style=s.new_tag('style',id='lafs-generated-design'); style.string=CSS; s.head.append(style)
    script=s.new_tag('script',id='lafs-generated-art'); script.string=ART+'\nconst meta='+json.dumps(meta,ensure_ascii=False).replace('<','\\u003c')+';document.querySelectorAll("[data-lafs-cover]").forEach(el=>{const m=meta[el.dataset.lafsCover];if(!m)return;const a=artFor(el.dataset.lafsCover,m.cat);el.style.backgroundColor=a.base;el.style.backgroundImage=a.art;el.style.color=a.fg;el.style.setProperty("--cover-ink",a.ink);});'; s.body.append(script)
    add_diagnosis_cta(s)
