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
        verdicts.append(dict(index=i+1,business_scope=True,job_specific=True,demand_supported=True,distinct_from_history=True,title_grounded=True,limited_value=True,scores=dict(WEIGHTS),blocking_issues=[]))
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
