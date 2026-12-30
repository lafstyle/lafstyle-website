"""Read-only review of the two revised public articles. No deployment or external tracking."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
import json
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "editorial-browser-review"
OUT.mkdir(exist_ok=True)
SLUGS = ["journal-901ba235f855", "journal-c33e6f436907"]
SIZES = [("desktop",1440,1000),("mobile",390,844),("small-mobile",320,720)]
server = ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
Thread(target=server.serve_forever,daemon=True).start()
base = "http://127.0.0.1:"+str(server.server_port)
report = []
failures = []

def check(condition, message):
    if not condition:
        failures.append(message)

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for slug in SLUGS:
            for label,width,height in SIZES:
                context = browser.new_context(viewport={"width":width,"height":height},
                    device_scale_factor=1,locale="ja-JP",is_mobile=label!="desktop",
                    has_touch=label!="desktop")
                # Block external analytics and requests. Map first-party static links to checkout.
                def route_request(route):
                    url=urlsplit(route.request.url)
                    if url.netloc == urlsplit(base).netloc:
                        route.continue_()
                    else:
                        route.abort()
                context.route("**/*",route_request)
                page=context.new_page()
                errors=[]
                local_errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("response",lambda r:local_errors.append(r.url+" "+str(r.status))
                        if r.url.startswith(base+"/") and r.status>=400 else None)
                url=base+"/column/"+slug+"/"
                page.goto(url,wait_until="load")
                page.evaluate("document.fonts.ready")
                # A lazy image can start its request one rendering frame after
                # scrolling. Wait for observable load/decode completion, not
                # merely the first decode() promise (which may reject early).
                for image in page.locator("main img").all():
                    if image.is_visible():
                        image.scroll_into_view_if_needed()
                        try:
                            page.wait_for_function(
                                "(img) => img.complete && img.naturalWidth > 0",
                                arg=image.element_handle(), timeout=10000)
                            image.evaluate("img => img.decode()")
                        except PlaywrightTimeout:
                            pass  # The brokenImages assertion below must fail.
                page.evaluate("window.scrollTo(0,0)")
                key=slug+"/"+label
                measurements=page.evaluate("""() => ({
                    viewport: document.documentElement.clientWidth,
                    scrollWidth: document.documentElement.scrollWidth,
                    bodyWidth: document.body.scrollWidth,
                    title: document.querySelector('h1').textContent,
                    sections: document.querySelectorAll('article h2[id^="section-"]').length,
                    tables: [...document.querySelectorAll('article .lafs-editorial-table')].map(t => {
                        const r=t.getBoundingClientRect(), f=t.closest('figure').getBoundingClientRect();
                        return {width:r.width,scrollWidth:t.scrollWidth,clientWidth:t.clientWidth,
                            contained:r.left>=f.left-1 && r.right<=f.right+1,
                            readable:parseFloat(getComputedStyle(t.querySelector('table')).fontSize)>=13};
                    }),
                    brokenImages: [...document.images].filter(i=>!i.complete || !i.naturalWidth).filter(i=>i.getBoundingClientRect().width>0).map(i=>i.getAttribute('src')),
                    meta:document.querySelector('meta[name="description"]').content
                })""")
                check(measurements["scrollWidth"]<=measurements["viewport"]+1,key+" page horizontal overflow")
                check(measurements["bodyWidth"]<=measurements["viewport"]+1,key+" body horizontal overflow")
                check(measurements["sections"]==6,key+" six sections")
                check(bool(measurements["tables"]) and all(t["contained"] and t["readable"] for t in measurements["tables"]),key+" table containment and minimum text size")
                check(bool(measurements["meta"]),key+" meta description")
                check(not measurements["brokenImages"],key+" broken or unloaded images: "+repr(measurements["brokenImages"]))
                page.screenshot(path=str(OUT/(slug+"-"+label+".png")),full_page=True,animations="disabled")
                toc=page.locator("article .journal-toc a")
                check(toc.count()==6,key+" TOC count")
                for a in toc.all():
                    href=a.get_attribute("href")
                    check(bool(href) and page.locator(href).count()==1,key+" target "+str(href))
                    a.click()
                    check(urlsplit(page.url).fragment==href[1:],key+" TOC click "+href)
                # Check visible navigation, related article, contact and diagnosis links.
                links=page.locator("main a[href]").evaluate_all("(as)=>as.map(a=>({href:a.href,text:a.innerText.trim()}))")
                tested=[]
                for link in links:
                    u=urlsplit(link["href"])
                    if u.netloc not in (urlsplit(base).netloc,"lafstyle.jp","www.lafstyle.jp") or (u.path==urlsplit(url).path and u.fragment):
                        continue
                    target=base+(u.path or "/")+("?" + u.query if u.query else "")+("#"+u.fragment if u.fragment else "")
                    if target in tested: continue
                    tested.append(target)
                    response=page.request.get(target)
                    check(response.ok,key+" link "+u.path+" status "+str(response.status))
                    if u.fragment and response.ok:
                        target_page=context.new_page()
                        target_page.goto(target,wait_until="domcontentloaded")
                        present=target_page.evaluate("(id)=>!!document.getElementById(id)",u.fragment)
                        check(present,key+" target anchor "+u.fragment)
                        target_page.close()
                check(not errors,key+" browser errors: "+repr(errors))
                check(not local_errors,key+" missing local resources: "+repr(local_errors))
                report.append({"page":slug,"device":label,"measurements":measurements,"checked_links":len(tested),"browser_errors":errors,"local_errors":local_errors})
                print(key,json.dumps(measurements,ensure_ascii=False),"links",len(tested),flush=True)
                context.close()
        browser.close()
finally:
    server.shutdown()
    (OUT/"report.json").write_text(json.dumps({"checks":report,"failures":failures},ensure_ascii=False,indent=2))
print("Browser review failures:",json.dumps(failures,ensure_ascii=False),flush=True)
if failures:
    raise SystemExit(1)
