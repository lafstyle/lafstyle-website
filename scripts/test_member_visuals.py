import json
import unittest
from member_visuals import render_visual, enrich_article, calculate, fmt
from decimal import Decimal

class VisualTest(unittest.TestCase):
    def setUp(self):
        self.base=dict(kind='bar_chart', heading='Comparison', title='CPA', basis='hypothetical', period='30 days', unit='JPY', left_label='Cost', right_label='CV', operation='ratio', source=None, rows=[dict(label='A',left='100000',right='20'),dict(label='B',left='100000',right='12')])
    def render(self, v=None, allowed=()):
        return render_visual(v or self.base, {'Comparison'}, set(allowed))
    def test_cpa(self):
        r=self.render()
        self.assertEqual([x['value'] for x in r['rows']], ['5000','8333.33'])
        self.assertIn('5000JPY',r['text'])
    def test_percent(self):
        self.assertEqual(calculate('percent','12','100'),Decimal(12))
    def test_rounding(self):
        self.assertEqual(fmt(Decimal('1.005')),'1.01')
    def test_zero_denominator(self):
        self.base['rows'][0]['right']='0'
        with self.assertRaises(ValueError): self.render()
    def test_unverified_source(self):
        self.base.update(basis='verified',source='https://example.org/source')
        with self.assertRaises(ValueError): self.render()
        self.assertEqual(self.render(allowed={'https://example.org/source'})['source'],'https://example.org/source')
    def test_duplicate_labels(self):
        self.base['rows'][1]['label']='A'
        with self.assertRaises(ValueError): self.render()
    def test_negative_bar(self):
        self.base['operation']='difference';self.base['rows'][0]['left']='0'
        with self.assertRaises(ValueError): self.render()
    def test_schema(self):
        self.base['rows'][0]['left']='NaN'
        with self.assertRaises(ValueError): self.render()
    def test_table(self):
        v=dict(kind='analysis_table',heading='Comparison',title='Table',columns=['Metric','Value'],rows=[['A','12'],['B','20']]);self.assertEqual(len(self.render(v)['rows']),2)
        v['rows'][0].pop()
        with self.assertRaises(ValueError):self.render(v)
    def test_enrichment(self):
        a=dict(title='Test',sections=[dict(heading='Comparison',body='Original')],visuals=[self.base])
        enrich_article(a,set())
        self.assertTrue(a['sections'][0]['body'].endswith('\n\n'+a['visuals'][0]['text']))
        json.dumps(a)

if __name__=='__main__':unittest.main(verbosity=2)
