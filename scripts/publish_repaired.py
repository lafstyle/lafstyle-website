"""Rebuild a production candidate from the exact final-check artifact, not a new AI run."""
import argparse, hashlib, json, shutil
from pathlib import Path
from bs4 import BeautifulSoup
from connect_publication import validate
from stage_publication import build
from audit_publication import article_digest


def prepare(root, work):
    final = work / 'final'
    repair = final / 'repair-output'
    article = json.loads((repair / 'candidate-article.json').read_text())
    result = json.loads((repair / 'repair-result.json').read_text())
    proof = result.get('primary_source_check', {})
    if proof.get('version') != 'STEP38-23' or proof.get('article_sha256') != article_digest(article):
        raise ValueError('Fresh primary-source audit required; rerun final check')
    import hashlib as _hash
    from datetime import datetime, timedelta, timezone
    sources = proof.get('sources', [])
    if not sources or {x['url'] for x in sources} != set(article['sources']): raise ValueError('Primary source mismatch')
    for x in sources:
        if _hash.sha256(x['primary_text'].encode()).hexdigest() != x['sha256'] or not timedelta(0) <= datetime.now(timezone.utc)-datetime.fromisoformat(x['retrieved_at']) <= timedelta(hours=24): raise ValueError('Primary source evidence invalid or expired')
    slug = 'journal-' + hashlib.sha256(article['title'].encode()).hexdigest()[:12]
    rel = Path('column') / slug
    source = final / 'publication-candidate' / rel
    preview = repair / 'preview' / rel
    if not source.is_dir() or any(p.is_symlink() for p in source.rglob('*')):
        raise ValueError('Invalid reviewed article directory')
    shutil.copytree(source, preview)
    page = BeautifulSoup((preview / 'index.html').read_text(), 'html.parser')
    for tag in page.find_all('script'):
        if ('googletagmanager.com/gtag/js' in tag.get('src', '') or
                "gtag('config'" in tag.get_text() or 'clarity.ms/tag/' in tag.get_text()):
            tag.decompose()
    for tag in page.find_all('meta', attrs={'name': 'robots'}):
        tag.decompose()
    page.head.append(page.new_tag('meta', attrs={'name': 'robots', 'content': 'noindex, nofollow'}))
    for tag in page.select('.journal-publication-date'):
        tag.decompose()
    (preview / 'index.html').write_text(str(page))
    validate(repair, work / 'original', work / 'review')
    return build(root, repair / 'preview', work / 'review', work / 'candidate', approved=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    import contextlib, sys
    with contextlib.redirect_stdout(sys.stderr):
        result = prepare(args.root, args.work)
    print(json.dumps(result, ensure_ascii=False, indent=2))
