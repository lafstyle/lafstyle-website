import unittest
import tempfile
import json
from pathlib import Path
from datetime import date
from journal_search_context import read_search_context, search_context_prompt

class SearchContextTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"search.json"
        self.today=date(2026,12,31)
        self.data={"property":"sc-domain:lafstyle.jp","source":"Google Search Console","date_from":"2026-11-30","date_to":"2026-12-27","retrieved_on":"2026-12-31","rows":[{"query":"synthetic brand","clicks":0,"impressions":6,"position":2},{"query":"synthetic service","clicks":0,"impressions":1,"position":31}]}
    def read(self):
        self.path.write_text(json.dumps(self.data),encoding="utf-8")
        return read_search_context(self.path,self.today)
    def test_sparse_data_is_not_market_demand(self):
        r=self.read()
        self.assertEqual(r["status"],"limited")
        self.assertEqual(r["returned_query_impressions"],7)
        self.assertFalse(r["market_search_volume_measured"])
        self.assertEqual(r["rows"][0]["ctr"],0)
    def test_missing_or_invalid_file(self):
        self.assertEqual(read_search_context(None,self.today)["status"],"unavailable")
        self.path.write_text("bad json")
        self.assertEqual(read_search_context(self.path,self.today)["status"],"unavailable")
    def test_wrong_property_rejected(self):
        self.data["property"]="sc-domain:example.com"
        self.assertEqual(self.read()["status"],"unavailable")
    def test_stale_period_rejected(self):
        self.data["date_from"]="2026-09-01"
        self.data["date_to"]="2026-09-28"
        self.assertEqual(self.read()["status"],"unavailable")
    def test_future_retrieval_rejected(self):
        self.data["retrieved_on"]="2027-01-01"
        self.assertEqual(self.read()["status"],"unavailable")
    def test_invalid_counts_and_duplicate_queries(self):
        self.data["rows"][0]["clicks"]=7
        self.assertEqual(self.read()["status"],"unavailable")
        self.data["rows"][0]["clicks"]=0
        self.data["rows"].append(dict(self.data["rows"][0]))
        self.assertEqual(self.read()["status"],"unavailable")
    def test_ctr_recalculated_and_context_limits(self):
        self.data["rows"][0].update(clicks=3,ctr=99)
        r=self.read()
        self.assertEqual(r["rows"][0]["ctr"],0.5)
        self.assertIn("市場全体の検索数ではない",search_context_prompt(r))
    def test_zero_queries_not_no_demand(self):
        self.data["rows"]=[]
        r=self.read()
        self.assertEqual(r["status"],"limited")
        self.assertEqual(r["returned_query_impressions"],0)
        self.assertFalse(r["market_search_volume_measured"])

if __name__=="__main__": unittest.main()
