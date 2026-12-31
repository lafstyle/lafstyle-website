import unittest
from journal_search_console import scores, summarize, choose_with_signals, fetch_signals, improvement_candidates
from unittest.mock import patch

class SearchSignalsTests(unittest.TestCase):
    def test_growth(self):
        current=[{"keys":["顧客調査"],"impressions":100},{"keys":["採用"],"impressions":100}]
        previous=[{"keys":["顧客調査"],"impressions":100},{"keys":["採用"],"impressions":20}]
        result=scores(current,previous)
        self.assertGreater(result["Recruitment marketing"],result["Customer research"])
    def test_low_volume(self):
        self.assertEqual(scores([{"keys":["採用"],"impressions":19}],[]),{})
    def test_split(self):
        result=summarize([{"keys":["採用 市場調査"],"impressions":100}])
        self.assertEqual(result["Customer research"],50)
        self.assertEqual(result["Recruitment marketing"],50)
    def test_ignore_unrelated(self):
        self.assertFalse(any(summarize([{"keys":["天気"],"impressions":100}]).values()))
    def test_fallback(self):
        self.assertEqual(choose_with_signals(["a","b"],{"generated":[]},{}),"a")
    def test_preserve_rotation(self):
        self.assertEqual(choose_with_signals(["a","b"],{"generated":[{"stock_topic":"a"}]},{"a":100}),"b")
    def test_tiebreak(self):
        self.assertEqual(choose_with_signals(["a","b"],{"generated":[]},{"b":2}),"b")

    def test_disabled(self):
        with patch.dict("os.environ", {"LAFS_GSC_ENABLED": "NO"}):
            self.assertEqual(fetch_signals(), ({}, "disabled"))
    def test_page_candidates(self):
        def row(path, impressions, clicks, position):
            return {"keys":["https://lafstyle.jp"+path],"impressions":impressions,"clicks":clicks,"position":position}
        result = improvement_candidates([
            row("/column/strategy/",200,2,5),
            row("/column/sns/",150,3,15),
            row("/column/line-secret/",500,0,5),
            row("/column/recruit/",50,0,5),
            row("/column/",1000,0,5)])
        self.assertEqual([x["path"] for x in result], ["/column/strategy/","/column/sns/"])
        self.assertEqual(result[0]["reasons"],["review_title_and_description"])
        self.assertEqual(result[1]["reasons"],["review_content_and_internal_links"])
    def test_invalid_metrics(self):
        self.assertEqual(improvement_candidates([{"keys":["https://lafstyle.jp/column/sns/"],"impressions":100,"clicks":101,"position":5}]), [])

if __name__ == "__main__":
    unittest.main()
