import unittest
from journal_search_console import scores, summarize, choose_with_signals, fetch_signals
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

if __name__ == "__main__":
    unittest.main()
