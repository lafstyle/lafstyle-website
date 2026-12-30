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


    def test_numbered_sources_and_schema(self):
        from journal_editorial_context import numbered_sources, numbered_theme_prompt
        sources=numbered_sources([{"url":"https://example.test/a","primary_text":"Evidence A"},{"url":"https://example.test/b","primary_text":"Evidence B"}])
        self.assertEqual([x["source_id"] for x in sources],["S1","S2"])
        props=proposal_schema(["S1","S2"])["properties"]["candidates"]["items"]["properties"]
        self.assertNotIn("demand_url",props)
        self.assertEqual(props["demand_source_id"]["enum"],["S1","S2"])
        self.assertIn("demand_source_id, demand_quote",numbered_theme_prompt(sources,[]))
    def test_unknown_id_and_forged_url(self):
        from journal_editorial_context import numbered_sources, resolve_source_ids
        sources=numbered_sources([{"url":"https://example.test/a","primary_text":"Evidence"}])
        raw={"candidates":[{"demand_source_id":"S1","demand_url":"https://fake.test"},{"demand_source_id":"S9","demand_url":"https://example.test/a"},{"demand_url":"https://example.test/a"}]}
        out=resolve_source_ids(raw,sources)
        self.assertEqual([x["demand_url"] for x in out["candidates"]],["https://example.test/a","",""])
        self.assertEqual(raw["candidates"][0]["demand_url"],"https://fake.test")
    def test_exact_quote_gate_after_resolution(self):
        from journal_editorial_context import numbered_sources, resolve_source_ids
        from test_journal_editorial_gate import fixture, SOURCES
        from journal_editorial_gate import select_theme
        p,r=fixture()
        for c in p["candidates"]:
            c["demand_source_id"]="S1"
            c["demand_url"]="https://fake.test"
        sources=numbered_sources(SOURCES)
        self.assertIsNotNone(select_theme(resolve_source_ids(p,sources),SOURCES,[],review=r)[0])
        for c in p["candidates"]: c["demand_quote"]="invented "*20
        self.assertIsNone(select_theme(resolve_source_ids(p,sources),SOURCES,[],review=r)[0])
    def test_duplicate_sources_rejected(self):
        from journal_editorial_context import numbered_sources
        with self.assertRaises(ValueError): numbered_sources([{"url":"a"},{"url":"a"}])

if __name__=="__main__": unittest.main()
