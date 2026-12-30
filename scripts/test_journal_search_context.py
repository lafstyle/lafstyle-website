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


class PublicSearchPrivacyTest(unittest.TestCase):
    def test_public_model_input_contains_only_fixed_categories(self):
        from journal_search_context import public_search_context
        raw={"status":"observed","source":"private-marker","property":"private-property",
             "date_from":"2026-11-01","rows":[{"query":"sns 集客","clicks":123456,"impressions":987654,"position":33.33,"ctr":0.1234},
             {"query":"person@example.invalid","clicks":1,"impressions":2,"position":1}]}
        hints=public_search_context(raw)
        self.assertEqual(hints["editorial_topic_hints"],["SNS活用"])
        self.assertEqual(set(hints),{"status","source","editorial_topic_hints","market_search_volume_measured","query_rows_retained","interpretation"})
        for secret in ("sns 集客","person@example.invalid","123456","987654","33.33","0.1234","private-property","2026-11-01","private-marker"):
            self.assertNotIn(secret,search_context_prompt(hints))
        self.assertFalse(hints["query_rows_retained"])
    def test_unknown_or_unavailable_context_does_not_invent_hints(self):
        from journal_search_context import public_search_context
        self.assertEqual(public_search_context({"status":"limited","rows":[{"query":"unknown"}]})["editorial_topic_hints"],[])
        self.assertEqual(public_search_context({"status":"unavailable","rows":[{"query":"sns 集客"}]})["editorial_topic_hints"],[])
    def test_collector_discards_unapproved_queries(self):
        from fetch_journal_search_context import make_snapshot
        snapshot=make_snapshot({"rows":[{"keys":["sns 集客"],"clicks":3,"impressions":24,"position":5.5},{"keys":["person@example.invalid"],"clicks":1,"impressions":2,"position":1}]},date(2026,12,31),date(2026,11,30),date(2026,12,27))
        self.assertEqual(len(snapshot["rows"]),1)
        self.assertEqual(snapshot["rows"][0]["query"],"sns 集客")
        self.assertNotIn("example.invalid",json.dumps(snapshot))
    def test_collector_requests_final_28_day_data(self):
        from fetch_journal_search_context import fetch_snapshot,ENDPOINT
        from unittest.mock import Mock
        session=Mock()
        session.post.return_value.json.return_value={"rows":[]}
        result=fetch_snapshot(session,date(2026,12,31))
        session.post.assert_called_once_with(ENDPOINT,json={"startDate":"2026-11-30","endDate":"2026-12-27","dimensions":["query"],"type":"web","dataState":"final","rowLimit":25000},timeout=30)
        session.post.return_value.raise_for_status.assert_called_once()
        self.assertEqual(result["rows"],[])
    def test_generator_uses_only_public_hints(self):
        import ast
        code=ast.parse(Path(__file__).with_name("generate_column.py").read_text(encoding="utf-8"))
        calls=[n for n in ast.walk(code) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="search_context_prompt"]
        self.assertEqual(len(calls),2)
        self.assertTrue(all(len(n.args)==1 and isinstance(n.args[0],ast.Name) and n.args[0].id=="search_hints" for n in calls))
        assignments=[n for n in ast.walk(code) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Subscript) and isinstance(t.value,ast.Name) and t.value.id=="research" and isinstance(t.slice,ast.Constant) and t.slice.value=="search_context" for t in n.targets)]
        self.assertEqual(len(assignments),1)
        self.assertTrue(isinstance(assignments[0].value,ast.Name) and assignments[0].value.id=="search_hints")

if __name__=="__main__": unittest.main()
