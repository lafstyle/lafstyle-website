import unittest
from journal_editorial_context import compact_history, proposal_schema, verdict_schema
from journal_editorial_gate import FIELDS, WEIGHTS

class EditorialContextTest(unittest.TestCase):
    def test_all_titles_preserved_in_order(self):
        rows=[{"title":"A","content":"a"*5000},{"title":"B","content":"short"},{"title":"C"}]
        compact=compact_history(rows)
        self.assertEqual([x["title"] for x in compact],["A","B","C"])
        self.assertEqual(len(compact[0]["content_excerpt"]),1400)
        self.assertTrue(compact[0]["excerpt_is_partial"])
        self.assertFalse(compact[1]["excerpt_is_partial"])
        self.assertEqual(compact[2]["content_excerpt"],"")
        self.assertEqual(len(rows[0]["content"]),5000)
    def test_proposal_schema_matches_gate(self):
        props=proposal_schema()["properties"]["candidates"]["items"]
        self.assertEqual(set(props["required"]),set(FIELDS)|{"scores","blocking_issues"})
        self.assertEqual(set(props["properties"]["scores"]["required"]),set(WEIGHTS))
    def test_verdict_schema_matches_gate(self):
        props=verdict_schema()["properties"]["verdicts"]["items"]
        self.assertEqual(set(props["required"]),{"index","business_scope","job_specific","demand_supported","distinct_from_history","title_grounded","limited_value","scores","blocking_issues"})
        self.assertEqual(set(props["properties"]["scores"]["required"]),set(WEIGHTS))

if __name__=="__main__": unittest.main()
