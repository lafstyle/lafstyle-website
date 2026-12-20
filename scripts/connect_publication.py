"""Fail-closed adapter for a private publication candidate; never authorizes publication."""
import argparse
import json
import hashlib
from pathlib import Path
from bs4 import BeautifulSoup

CHECKS = {'source_accuracy','regional_availability','numerical_accuracy','claims','practical_accuracy','visual_rights'}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def validate(repair, original, output):
    def read(folder, name):
        return json.loads((folder / name).read_text())
    result = read(repair, 'repair-result.json')
    article = read(repair, 'candidate-article.json')
    report = read(repair, 'candidate-quality-report.json')
    old = read(original, 'article.json')
    old_report = read(original, 'quality-report.json')
    require(result.get('status') == 'review_candidate' and result.get('preview_generated') is True, 'Repair or render did not pass')
    require(result.get('publication_allowed') is False and result.get('human_review_required') is True, 'Unexpected approval state')
    score = result.get('revised_score')
    require(type(score) is int and 90 <= score <= 100, 'Revised score gate')
    final = result['attempts'][-1]
    ai = final['independent_review']
    require(not final['issues'] and not ai['issues'] and set(ai['checks']) == CHECKS and all(v == 'pass' for v in ai['checks'].values()), 'Independent gate')
    require(final['rescore']['score'] == score and not final['rescore']['blocking_issues'], 'Rescore gate')
    require(report['history'][-1]['score'] == score and report['history'][-1]['stage'] == 'repair_rescore' and not report['history'][-1]['issues'], 'Report gate')
    require(report.get('automatic_checks_passed') is True and report.get('statistics_test') is False and report.get('human_review_required') is True, 'Production eligibility gate')
    require(report['article_type'] in ('stock','flow') and report['article_type'] == old_report['article_type'] == article['content_type'], 'Article type mismatch')
    require(report['title'] == article['title'] == old['title'] and report['sources'] == old_report['sources'], 'Title or sources changed')
    require({k:v for k,v in article.items() if k not in ('body','description')} == {k:v for k,v in old.items() if k not in ('body','description')}, 'Unexpected article changes')
    slug = 'journal-' + hashlib.sha256(article['title'].encode()).hexdigest()[:12]
    page = BeautifulSoup((repair/'preview'/'column'/slug/'index.html').read_text(), 'html.parser')
    require(len(page.find_all('h1')) == 1 and page.h1.get_text(strip=True) == article['title'], 'Rendered title mismatch')
    require(any('noindex' in m.get('content','') for m in page.find_all('meta', attrs={'name':'robots'})), 'Preview must remain private from indexing')
    output.mkdir()
    for name, data in [('article.json',article),('quality-report.json',report)]:
        (output/name).write_text(json.dumps(data,ensure_ascii=False,indent=2))
    print('Verified repaired candidate; human approval still required')

if __name__ == '__main__':
    p=argparse.ArgumentParser()
    for name in ('repair','original','output'):
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    validate(a.repair,a.original,a.output)
