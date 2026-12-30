"""Provisional editorial scoring with fail-closed evidence checks."""
import re
from difflib import SequenceMatcher

WEIGHTS = dict(persona=15, job=25, urgency=20, originality=15, business=15, demand=10)
ANGLES = set("疑問提起,危機感・損失回避,常識破壊,逆説,自己診断,比較,未来予測,タブー・本音,共感,問題解決,事例,データ,意思決定,機会発見".split(","))
FIELDS = ("title", "persona", "situation", "functional_job", "emotional_job", "social_job", "alternative", "decision", "angle", "distinctive_insight", "demand_url", "demand_quote", "demand_explanation")

def norm(value):
    return re.sub(r"\s+", " ", value).strip()

def select_theme(proposal, sources, existing):
    candidates = proposal.get("candidates", [])
    if not isinstance(candidates, list) or len(candidates) != 3:
        return None, [{"issues": ["Exactly three candidates required"]}]
    if any(not isinstance(c, dict) for c in candidates):
        return None, [{"issues": ["Invalid candidates"]}]
    if any(not isinstance(c.get("angle"), str) for c in candidates) or len({c["angle"] for c in candidates}) != 3:
        return None, [{"issues": ["Three distinct angles required"]}]
    assessments, eligible = [], []
    for c in candidates:
        issues = []
        if any(not isinstance(c.get(k), str) or not c[k].strip() for k in FIELDS):
            assessments.append({"candidate": c, "issues": ["Missing editorial fields"]})
            continue
        if c["angle"] not in ANGLES:
            issues.append("Unknown angle")
        scores = c.get("scores")
        valid = isinstance(scores, dict) and set(scores) == set(WEIGHTS) and all(type(scores[k]) is int and 0 <= scores[k] <= v for k,v in WEIGHTS.items())
        total = sum(scores.values()) if valid else 0
        if total < 85 or not valid or scores["demand"] < 5:
            issues.append("Score or demand below threshold")
        if c.get("blocking_issues") != []:
            issues.append("Editorial blocking issues")
        quote = norm(c["demand_quote"])
        if len(quote) < 40 or not any(a.get("url") == c["demand_url"] and quote in norm(a.get("primary_text", "")) for a in sources):
            issues.append("Demand evidence quote not verified")
        if any(SequenceMatcher(None, c["title"], a.get("title", "")).ratio() >= .65 for a in existing):
            issues.append("Similar historical title")
        assessments.append({"candidate": c, "score": total, "issues": issues})
        if not issues:
            eligible.append((total, c))
    return (max(eligible, key=lambda x:x[0])[1] if eligible else None), assessments
