import json, os, subprocess, tempfile
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit
from journal_editorial_context import history_fields

BRANCH = 'journal-history'
FILE = Path('journal-history.json')

def load_history():
    if not FILE.exists():
        return {'generated': [], 'published': []}
    data = json.loads(FILE.read_text())
    if not all(isinstance(data.get(k), list) for k in ('generated', 'published')):
        raise ValueError('Invalid journal history')
    return data

def choose_type(data):
    published = data['published']
    n = sum(x.get('article_type') in ('stock','flow') for x in published)
    stock = sum(x.get('article_type') == 'stock' for x in published)
    return 'stock' if stock < (3*(n+1)+2)//5 else 'flow'

def choose_topic(topics, data):
    used = [x.get('stock_topic') for x in data['generated']]
    return min(topics, key=lambda t: (used.count(t), max((i for i,v in enumerate(used) if v == t), default=-1)))

def canonical(url):
    u = urlsplit(url)
    return (u.netloc.lower(), u.path.rstrip('/'))

def unused_news(items, data):
    used = {canonical(x['announcement_url']) for x in data['generated'] + data['published'] if x.get('announcement_url')}
    return [x for x in items if canonical(x['url']) not in used]

def git(*args, **kwargs):
    return subprocess.run(['git', *args], check=True, text=True, stdout=subprocess.PIPE, **kwargs).stdout.strip()

def fetch():
    remote = git('ls-remote', '--heads', 'origin', 'refs/heads/'+BRANCH)
    if not remote:
        return None
    git('fetch', 'origin', 'refs/heads/'+BRANCH)
    return git('rev-parse', 'FETCH_HEAD')

def restore():
    parent = fetch()
    if parent:
        FILE.write_text(git('show', parent+':journal-history.json')+'\n')
    else:
        FILE.write_text(json.dumps({'generated': [], 'published': []}))
    load_history()
    print('History restored:', parent or 'new ledger')

def record():
    data = load_history()
    report = json.loads(Path('quality-report.json').read_text())
    article = json.loads(Path('article.json').read_text())
    media = json.loads(Path('journal-preview/media-report.json').read_text())
    if report.get('automatic_checks_passed') is not True or report.get('history_version') != 'STEP35':
        raise ValueError('Quality or version gate failed')
    run = os.environ['GITHUB_RUN_ID']
    if any(x.get('run_id') == run for x in data['generated']):
        return
    data['generated'].append({'run_id':run,'date':datetime.now(timezone.utc).isoformat(),'title':article['title'],'description':article['description'],'article_type':report['article_type'],'stock_topic':report.get('stock_topic'),'announcement_url':(report.get('selected_announcement') or {}).get('url'),'photo_source':media.get('photo_source'),'editorial_angle':report.get('editorial_angle'),**history_fields(report.get('editorial_history_fields'))})
    FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n')
    save_history('Record reviewed draft')
    print('Generation history saved; no article published')

def save_history(message):
    parent = fetch()
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp)/'index'), GIT_AUTHOR_NAME='LaFS Journal', GIT_AUTHOR_EMAIL='actions@users.noreply.github.com', GIT_COMMITTER_NAME='LaFS Journal', GIT_COMMITTER_EMAIL='actions@users.noreply.github.com')
        blob = git('hash-object','-w',str(FILE))
        git('update-index','--add','--cacheinfo','100644,'+blob+',journal-history.json',env=env)
        tree = git('write-tree',env=env)
        commit = git('commit-tree',tree,*(['-p',parent] if parent else []),'-m',message,env=env)
        git('push','origin',commit+':refs/heads/'+BRANCH)

def record_published(run, url, title):
    restore()
    data = load_history()
    if any(x.get('run_id') == run for x in data['published']):
        return
    item = next((x for x in data['generated'] if x.get('run_id') == run), None)
    if not item or item['title'] != title or item['article_type'] not in ('stock','flow'):
        raise ValueError('Published article does not match generation history')
    if any(x.get('url') == url for x in data['published']):
        raise ValueError('Duplicate published URL')
    data['published'].append(dict(item, url=url, published_at=datetime.now(timezone.utc).isoformat()))
    FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n')
    save_history('Record verified publication')

if __name__ == '__main__':
    import sys
    {'restore':restore,'record':record}[sys.argv[1]]()
