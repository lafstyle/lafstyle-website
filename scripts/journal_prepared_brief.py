"""Optional, explicitly selected editorial brief for an isolated drafting pilot.

A prepared brief is not an independently scored theme or publication approval.
The normal three-candidate gate remains the default. The complete article
still passes the existing article validation, review and publication gates.
"""
import os
from difflib import SequenceMatcher
from journal_editorial_gate import FIELDS, ANGLES, same_specific_decision
from audit_publication import normalize_quote

BRIEF_ID="content-planning-sales-questions-v1"
TOPIC="Content planning"
BRIEF={
    "title":"営業で繰り返し聞かれる質問をコラムに変える｜記事化・FAQ化・保留の判断手順",
    "persona":"専任編集者がおらず営業と兼務する中小企業の広報・マーケティング責任者。次月の制作予算と記事企画を決める立場。",
    "situation":"翌月の編集会議で、営業や問い合わせ対応から集めた質問のうち何を公開記事にするか決める。少人数のため取材と更新に割ける時間が限られる。",
    "functional_job":"営業質問を匿名化し、購入前の意思決定を助ける質問を、コラム・FAQ・個別対応・保留に分類する編集会議の判断表を作る。",
    "emotional_job":"検索キーワードだけで企画する不安を減らし、少ない制作時間を読者に有用な内容へ配分したい。",
    "social_job":"営業担当や責任者へ、選定理由、取材担当、必要な根拠、公開後の確認方法を説明できる状態にする。",
    "alternative":"検索数だけで記事を選ぶ、営業資料をそのまま公開する、よくある質問をすべて長文記事にする。どれも質問の背景や公開可能な根拠を区別できない。",
    "decision":"営業質問の意図が複数社に共通し比較や判断手順を必要とし、公開できる根拠がある場合はコラム。短い定型回答で完結する場合はFAQ。個別条件や守秘情報が必要なら個別対応。根拠不足は保留して調査担当を決める。",
    "angle":"意思決定",
    "distinctive_insight":"質問原文、読者の次の判断、必要な根拠、公開可否、媒体、担当・期限、公開後の商談や問い合わせの変化を一行にした企画表。架空の例を使って分類し、頻出回数だけで価値を決めない。個人情報・顧客情報・守秘情報の公開を避ける。",
    "demand_url":"https://developers.google.com/search/docs/fundamentals/creating-helpful-content",
    "demand_quote":"After reading your content, will someone leave feeling they've learned enough about a topic to help achieve their goal?",
    "demand_explanation":"Googleの公式ガイドが読者の目的達成に役立つかを評価観点として挙げている。営業質問の分類表はLaFS独自の実務提案であり、検索順位保証や検索需要の測定値ではない。"
}

def configured_brief():
    mode=os.getenv("JOURNAL_PREPARED_BRIEF","")
    preflight=os.getenv("JOURNAL_PREPARED_BRIEF_PREFLIGHT","")=="1"
    if not mode:
        if preflight: raise ValueError("Prepared brief required for preflight")
        return None
    if not (mode==BRIEF_ID and os.getenv("GITHUB_ACTIONS")=="true"
        and os.getenv("GITHUB_REPOSITORY")=="lafstyle/lafstyle-website"
        and os.getenv("GITHUB_REF")=="refs/heads/editorial-jtbd-review"
        and os.getenv("LAFS_ISOLATED_EDITORIAL_TEST")=="1"
        and os.getenv("JOURNAL_TYPE")=="stock" and os.getenv("JOURNAL_TOPIC")==TOPIC
        and os.getenv("LAFS_THEME_ONLY_TEST")!="1"):
        raise ValueError("Prepared brief isolated runtime required")
    if preflight and os.getenv("GEMINI_API_KEY"):
        raise ValueError("Preflight must not receive paid API credentials")
    return dict(BRIEF)

def verify_prepared_brief(brief,sources,existing):
    if not isinstance(brief,dict) or set(brief)!=set(FIELDS) or any(not isinstance(v,str) or not v.strip() for v in brief.values()):
        raise ValueError("Prepared brief incomplete")
    if brief["angle"] not in ANGLES:
        raise ValueError("Prepared brief angle")
    quote=normalize_quote(brief["demand_quote"])
    if len(quote)<40 or not any(x.get("url")==brief["demand_url"] and isinstance(x.get("primary_text"),str)
        and quote in normalize_quote(x["primary_text"]) for x in sources):
        raise ValueError("Prepared brief evidence unavailable")
    if not existing or any(not isinstance(x,dict) or not isinstance(x.get("title"),str) or not x["title"].strip() for x in existing):
        raise ValueError("Prepared brief history unavailable")
    if any(SequenceMatcher(None,brief["title"],x["title"]).ratio()>=.65
        or same_specific_decision(brief,x) for x in existing):
        raise ValueError("Prepared brief duplicates historical article")
    return dict(brief)
