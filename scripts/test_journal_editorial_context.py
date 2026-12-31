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
        self.assertEqual(set(props["required"]),{"index","business_scope","job_specific","demand_supported","distinct_from_history","title_grounded","limited_value","scores","score_reasons","blocking_issues"})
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


    def test_review_excerpt_preserves_context(self):
        from journal_editorial_context import review_evidence
        quote="A substantive source quotation with more than forty characters."
        full="x"*5000+" BEFORE "+quote+" AFTER "+"y"*5000
        p={"candidates":[{"demand_url":"a","demand_quote":quote}]}
        row=review_evidence(p,[{"url":"a","primary_text":full}],radius=100)[0]
        self.assertTrue(row["quote_verified"])
        excerpt=row["excerpts"][0]
        self.assertIn(" BEFORE "+quote+" AFTER ",excerpt["text"])
        self.assertEqual(excerpt["text"],full[excerpt["start"]:excerpt["end"]])
        self.assertTrue(excerpt["partial"])
        self.assertLess(len(excerpt["text"]),300)
    def test_review_rejects_wrong_url_short_and_missing_quote(self):
        from journal_editorial_context import review_evidence
        quote="A substantive source quotation with more than forty characters."
        p={"candidates":[{"demand_url":"b","demand_quote":quote},{"demand_url":"a","demand_quote":"short"},{"demand_url":"a","demand_quote":"invented "*20}]}
        rows=review_evidence(p,[{"url":"a","primary_text":quote+" short"}])
        self.assertTrue(all(not r["quote_verified"] and not r["excerpts"] for r in rows))
    def test_multiple_matches_are_separate(self):
        from journal_editorial_context import review_evidence
        quote="A substantive source quotation with more than forty characters."
        full=("before "+quote+" after "+"x"*300)*4
        row=review_evidence({"candidates":[{"demand_url":"a","demand_quote":quote}]},[{"url":"a","primary_text":full}],radius=10)[0]
        self.assertEqual(len(row["excerpts"]),3)
        self.assertTrue(row["additional_matches_omitted"])
        for ex in row["excerpts"]: self.assertIn(quote,ex["text"])
    def test_blind_review_does_not_mutate_proposal(self):
        from journal_editorial_context import compact_review_prompt
        from test_journal_editorial_gate import fixture,SOURCES
        p,r=fixture()
        prompt=compact_review_prompt(p,SOURCES,[])
        self.assertNotIn('"scores":',prompt)
        self.assertIn("scores",p["candidates"][0])
        self.assertIn("quote_verified",prompt)
        self.assertIn(SOURCES[0]["primary_text"],prompt)


    def test_checkpoint_roundtrip_and_source_binding(self):
        from journal_editorial_context import checkpoint_fingerprint,make_proposal_checkpoint,load_proposal_checkpoint,numbered_sources
        from test_journal_editorial_gate import fixture,SOURCES
        from copy import deepcopy
        p,_=fixture()
        for c in p["candidates"]: c["demand_source_id"]="S1"
        sources=numbered_sources(SOURCES)
        key=checkpoint_fingerprint(sources,[],[],"stock")
        cp=make_proposal_checkpoint(p,key)
        self.assertEqual(load_proposal_checkpoint(cp,key,sources),p)
        changed=deepcopy(sources)
        changed[0]["primary_text"]+=" changed"
        for invalid in (checkpoint_fingerprint(changed,[],[],"stock"),checkpoint_fingerprint(sources,[{"title":"new"}],[],"stock"),checkpoint_fingerprint(sources,[],[{"title":"new"}],"stock"),checkpoint_fingerprint(sources,[],[],"flow")):
            with self.assertRaises(ValueError): load_proposal_checkpoint(cp,invalid,sources)
    def test_checkpoint_invalid_schema_and_unknown_id(self):
        from journal_editorial_context import make_proposal_checkpoint,load_proposal_checkpoint,numbered_sources
        from test_journal_editorial_gate import fixture,SOURCES
        p,_=fixture()
        sources=numbered_sources(SOURCES)
        for c in p["candidates"]: c["demand_source_id"]="S9"
        with self.assertRaises(ValueError): load_proposal_checkpoint(make_proposal_checkpoint(p,"key"),"key",sources)
        for cp in (None,{},{"version":1,"stage":"approved","fingerprint":"key","raw_proposal":p},make_proposal_checkpoint({"candidates":[]},"key")):
            with self.assertRaises(ValueError): load_proposal_checkpoint(cp,"key",sources)
    def test_checkpoint_never_grants_approval(self):
        from journal_editorial_context import make_proposal_checkpoint,load_proposal_checkpoint,numbered_sources,resolve_source_ids
        from test_journal_editorial_gate import fixture,SOURCES
        from journal_editorial_gate import select_theme
        p,r=fixture()
        for c in p["candidates"]: c["demand_source_id"]="S1"
        sources=numbered_sources(SOURCES)
        restored=resolve_source_ids(load_proposal_checkpoint(make_proposal_checkpoint(p,"key"),"key",sources),sources)
        self.assertIsNone(select_theme(restored,SOURCES,[],review=None)[0])
        self.assertIsNotNone(select_theme(restored,SOURCES,[],review=r)[0])


    def test_reviewed_history_roundtrip_blocks_repeated_decision(self):
        import json,os,tempfile
        from pathlib import Path
        from unittest.mock import patch
        import journal_history as h
        from journal_editorial_context import history_fields,generated_history_rows,compact_history
        from journal_editorial_gate import select_theme
        from test_journal_editorial_gate import fixture,SOURCES
        p,r=fixture()
        decision="広告の追加予算を有効商談獲得単価から判断する"
        theme=dict(p["candidates"][0],decision=decision)
        theme["search_context"]={"query":"PRIVATE_TEST_MARKER"}
        theme["demand_quote"]="SOURCE_TEST_MARKER"
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            inputs={"article.json":{"title":"既存の予算判断記事","description":"過去の説明"},
                    "quality-report.json":{"automatic_checks_passed":True,"history_version":"STEP35","article_type":"stock","editorial_angle":theme["angle"],"editorial_history_fields":history_fields(theme)},
                    "journal-preview/media-report.json":{}}
            for name,obj in inputs.items():
                target=root/name
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_text(json.dumps(obj),encoding="utf-8")
            old=Path.cwd()
            try:
                os.chdir(root)
                with patch.object(h,"save_history") as save,patch.dict(os.environ,{"GITHUB_RUN_ID":"offline-history-1"}):
                    h.record()
                    h.record()
                    save.assert_called_once()
                ledger=h.load_history()
            finally:
                os.chdir(old)
        self.assertEqual(len(ledger["generated"]),1)
        history=generated_history_rows(ledger["generated"])
        self.assertEqual(history[0]["decision"],decision)
        self.assertEqual(compact_history(history)[0]["decision"],decision)
        self.assertNotIn("PRIVATE_TEST_MARKER",str(ledger))
        self.assertNotIn("SOURCE_TEST_MARKER",str(ledger))
        for c in p["candidates"]:c["decision"]=decision
        self.assertIsNone(select_theme(p,SOURCES,history,review=r)[0])

    def test_legacy_and_bounded_history_projection(self):
        from journal_editorial_context import history_fields,generated_history_rows,compact_history
        self.assertEqual(history_fields(None),{})
        self.assertEqual(history_fields({"decision":" ","functional_job":1,"extra":"discard"}),{})
        self.assertEqual(len(history_fields({"decision":"a"*600})["decision"]),500)
        history=generated_history_rows([{"title":"旧記事","description":"旧記事の説明"}])
        self.assertNotIn("decision",history[0])
        self.assertEqual(compact_history(history)[0]["content_excerpt"],"旧記事の説明")
        self.assertEqual(compact_history([{"title":"旧記事","description":"説明"}])[0]["content_excerpt"],"説明")


class SourceScopeTest(unittest.TestCase):
    def setUp(self):
        from journal_source_scope import SBA_MARKET_PATH,START,END,REQUIRED
        self.url="https://www.sba.gov"+SBA_MARKET_PATH
        self.start,self.end,self.required=START,END,REQUIRED
        self.chapter=START+" "+("Synthetic evidence about market research. "*20)+" ".join(x+" "+("Synthetic relevant information. "*10) for x in REQUIRED)
        self.raw="Unrelated guide navigation "+self.chapter+" "+END+" Lean startup business plans and loan details."
    def test_extract_only_target_chapter(self):
        from journal_source_scope import scoped_primary_text
        # The extractor deliberately collapses whitespace; preserve every word in order.
        self.assertEqual(scoped_primary_text(self.url,self.raw)," ".join(self.chapter.split()))
    def test_changed_or_missing_boundaries_fail_closed(self):
        from journal_source_scope import scoped_primary_text
        for raw in (self.raw.replace(self.start,"Changed"),self.raw.replace(self.end,"Changed"),self.raw+self.start,self.raw.replace(self.required[1],"Changed"),self.end+" "+self.chapter,self.raw.replace(self.start,self.start+" Lean startup business plans ")):
            with self.subTest(raw_length=len(raw)):
                with self.assertRaises(ValueError): scoped_primary_text(self.url,raw)
    def test_other_sources_unchanged(self):
        from journal_source_scope import scoped_primary_text
        for url in ("https://www.sba.gov/business-guide/manage-your-business/manage-your-finances","https://developers.google.com/search/docs/fundamentals/creating-helpful-content"):
            self.assertEqual(scoped_primary_text(url,self.raw),self.raw)


if __name__=="__main__": unittest.main()
