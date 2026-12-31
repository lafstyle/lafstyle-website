import unittest
from copy import deepcopy
from journal_editorial_gate import WEIGHTS, select_theme, angle_balance

QUOTE = "Synthetic test fixture: small businesses struggle to identify the actual cost of acquiring qualified customers."
URL = "https://example.test/evidence"
SOURCES = [{"url": URL, "primary_text": QUOTE}]

def fixture():
    candidates=[]
    verdicts=[]
    for i, (title, angle) in enumerate(zip(["広告費を増やす前に確認したいこと","商談が消える見積書の盲点","採用予算はどこに配分する？"],["疑問提起","危機感・損失回避","比較"])):
        candidates.append(dict(title=title, angle=angle, persona="経営者", situation="予算会議", functional_job="判断する", emotional_job="不安を減らす", social_job="説明する", alternative="現状維持", decision="予算配分", distinctive_insight="判断条件", demand_url=URL, demand_quote=QUOTE, demand_explanation="fixture", scores=dict(WEIGHTS), blocking_issues=[], registration_value="詳細比較", practical_asset="計算表", public_value="初期診断"))
        verdicts.append(dict(index=i+1,business_scope=True,job_specific=True,demand_supported=True,distinct_from_history=True,title_grounded=True,limited_value=True,scores=dict(WEIGHTS),score_reasons={k:"Synthetic test reason for "+k for k in WEIGHTS},blocking_issues=[]))
    return {"candidates":candidates},{"verdicts":verdicts}

class EditorialGateTest(unittest.TestCase):
    def run_gate(self,p,r,**kwargs):
        return select_theme(p,SOURCES,[],review=r,**kwargs)[0]
    def test_valid(self):
        p,r=fixture()
        self.assertIsNotNone(self.run_gate(p,r))
    def test_no_review(self):
        p,r=fixture()
        self.assertIsNone(self.run_gate(p,None))
    def test_bad_review_schema(self):
        p,r=fixture()
        r["verdicts"][2]["index"]=1
        self.assertIsNone(self.run_gate(p,r))
    def test_unverified_quote(self):
        p,r=fixture()
        for c in p["candidates"]: c["demand_quote"]="fake "*20
        self.assertIsNone(self.run_gate(p,r))
    def test_consumer_scope(self):
        p,r=fixture()
        for v in r["verdicts"]: v["business_scope"]=False
        self.assertIsNone(self.run_gate(p,r))
    def test_independent_lower_score(self):
        p,r=fixture()
        for v in r["verdicts"]: v["scores"]["job"]=0
        self.assertIsNone(self.run_gate(p,r))
    def test_low_demand(self):
        p,r=fixture()
        for v in r["verdicts"]: v["scores"]["demand"]=4
        self.assertIsNone(self.run_gate(p,r))
    def test_duplicate_title(self):
        p,r=fixture()
        self.assertIsNone(select_theme(p,SOURCES,[{"title":c["title"]} for c in p["candidates"]],review=r)[0])
    def test_limited_asset(self):
        p,r=fixture()
        for c in p["candidates"]: c.pop("practical_asset")
        self.assertIsNone(self.run_gate(p,r,limited=True))
    def test_limited_pass(self):
        p,r=fixture()
        self.assertIsNotNone(self.run_gate(p,r,limited=True))
    def test_balance(self):
        p,r=fixture()
        history=[{"editorial_angle":"疑問提起"}]*25
        self.assertEqual(sum(x["recent_count"] for x in angle_balance(history)),20)
        self.assertNotEqual(self.run_gate(p,r,history=history)["angle"],"疑問提起")
    def test_malformed(self):
        p,r=fixture()
        self.assertIsNone(select_theme(p,[{"url":URL,"primary_text":None}],[],review=r)[0])
    def test_bool_score(self):
        p,r=fixture()
        for c in p["candidates"]: c["scores"]["demand"]=True
        self.assertIsNone(self.run_gate(p,r))

    def test_specific_decision_repeat_blocks_even_perfect_review(self):
        p,r=fixture()
        decision="広告の追加予算を有効商談獲得単価から判断する"
        for c in p["candidates"]: c["decision"]=decision
        old=[{"title":"過去の投資判断の手順","decision":decision+"。"}]
        for limited in (False,True):
            selected,assessments=select_theme(p,SOURCES,old,review=r,limited=limited)
            self.assertIsNone(selected)
            self.assertTrue(all("Repeated specific historical decision" in a["issues"] for a in assessments))

    def test_specific_job_with_matching_decision_blocks(self):
        from journal_editorial_gate import same_specific_decision
        c={"decision":"翌月の予算配分","functional_job":"媒体ごとの有効商談獲得費用を比較する"}
        self.assertTrue(same_specific_decision(c,{"decision":"翌月の予算配分。","functional_job":c["functional_job"]}))
        self.assertFalse(same_specific_decision(c,{"decision":"翌月の予算配分","functional_job":"採用応募数を比較する"}))

    def test_generic_words_and_missing_metadata_do_not_block(self):
        from journal_editorial_gate import same_specific_decision
        c={"decision":"予算配分","functional_job":"判断する"}
        for old in (c,{},{"decision":None,"functional_job":123}):
            self.assertFalse(same_specific_decision(c,old))
        p,r=fixture()
        self.assertIsNotNone(select_theme(p,SOURCES,[{"title":"別の記事",**c}],review=r)[0])

    def test_only_repeated_candidate_excluded(self):
        p,r=fixture()
        decision="広告の追加予算を有効商談獲得単価から判断する"
        p["candidates"][0]["decision"]=decision
        chosen,checks=select_theme(p,SOURCES,[{"title":"過去の投資判断","decision":decision}],review=r)
        self.assertIsNotNone(chosen)
        self.assertNotEqual(chosen["title"],p["candidates"][0]["title"])
        self.assertIn("Repeated specific historical decision",checks[0]["issues"])

    def test_negative_independent_review_flags_override_verified_quote(self):
        for flag in ("business_scope","demand_supported","distinct_from_history"):
            p,r=fixture()
            for v in r["verdicts"]:v[flag]=False
            selected,checks=select_theme(p,SOURCES,[],review=r)
            self.assertIsNone(selected)
            self.assertTrue(all("Independent editorial evidence review not passed" in a["issues"] for a in checks))

    def test_proposal_and_review_receive_explicit_scope(self):
        from journal_editorial_context import numbered_sources, numbered_theme_prompt, compact_review_prompt
        p,r=fixture()
        scope="広告投資判断の専用領域"
        proposal=numbered_theme_prompt(numbered_sources(SOURCES),[],scope=scope)
        review=compact_review_prompt(p,SOURCES,[],scope=scope)
        for prompt in (proposal,review):
            self.assertIn(scope,prompt)
        self.assertIn("3案すべてをその課題領域内に限定",proposal)
        self.assertIn("business_scope=false",review)
        self.assertIn("demand_supported=false",review)
        self.assertIn("distinct_from_history=false",review)

    def test_score_reasons_required_and_retained(self):
        p,r=fixture()
        selected,checks=select_theme(p,SOURCES,[],review=r)
        self.assertIsNotNone(selected)
        self.assertEqual(checks[0]["score_reasons"],r["verdicts"][0]["score_reasons"])
        for v in r["verdicts"]: v.pop("score_reasons")
        selected,checks=select_theme(p,SOURCES,[],review=r)
        self.assertIsNone(selected)
        self.assertTrue(all("Independent score reasons missing or invalid" in a["issues"] for a in checks))

    def test_malformed_score_reasons_block(self):
        for bad in ("", "  ", "15/15点", 15, "a"*241):
            p,r=fixture()
            for v in r["verdicts"]: v["score_reasons"]["persona"]=bad
            self.assertIsNone(self.run_gate(p,r),repr(bad))
        for missing in ("persona","demand"):
            p,r=fixture()
            for v in r["verdicts"]: v["score_reasons"].pop(missing)
            self.assertIsNone(self.run_gate(p,r))

    def test_score_reason_schema_and_rubric(self):
        from journal_editorial_context import verdict_schema
        from journal_editorial_gate import theme_prompt,review_prompt,SCORING_RUBRIC
        item=verdict_schema()["properties"]["verdicts"]["items"]
        self.assertIn("score_reasons",item["required"])
        self.assertEqual(set(item["properties"]["score_reasons"]["required"]),set(WEIGHTS))
        p,r=fixture()
        self.assertIn(SCORING_RUBRIC,theme_prompt(SOURCES,[]))
        self.assertIn(SCORING_RUBRIC,review_prompt(p,SOURCES,[]))
