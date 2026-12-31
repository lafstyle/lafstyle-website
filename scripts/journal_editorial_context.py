"""Reduce redundant prompt context while preserving historical titles and evidence."""
import re
from journal_editorial_gate import FIELDS, WEIGHTS

HISTORY_FIELDS=("functional_job","emotional_job","social_job","situation","decision","distinctive_insight")

def history_fields(record):
    """Retain only bounded editorial metadata; never copy evidence or search rows."""
    if not isinstance(record,dict):
        return {}
    return {k:record[k].strip()[:500] for k in HISTORY_FIELDS
            if isinstance(record.get(k),str) and record[k].strip()}

def compact_history(existing):
    rows=[]
    for item in existing:
        title=item["title"]
        content=item.get("content",item.get("description",""))
        # Keep the original leading context, not an invented summary.
        excerpt=re.sub(r"\s+"," ",content).strip()[:1400] if isinstance(content,str) else ""
        rows.append({"title":title,"content_excerpt":excerpt,"excerpt_is_partial":len(content)>1400 if isinstance(content,str) else False,
                     **history_fields(item)})
    return rows

def generated_history_rows(generated):
    """Project public generation records into the exact and semantic gates."""
    return [{"title":x["title"],"path":"generation-history","content":x.get("description",""),
             **history_fields(x)} for x in generated if isinstance(x,dict) and x.get("title")]

def _scores():
    return {"type":"OBJECT","required":list(WEIGHTS),"properties":{k:{"type":"INTEGER"} for k in WEIGHTS}}

def _array_object(name,properties):
    return {"type":"OBJECT","required":[name],"properties":{name:{"type":"ARRAY","items":{"type":"OBJECT","required":list(properties),"properties":properties}}}}

def proposal_schema(source_ids=None):
    fields={k:{"type":"STRING"} for k in FIELDS}
    if source_ids is not None:
        del fields["demand_url"]
        fields["demand_source_id"]={"type":"STRING","enum":list(source_ids)}
    fields["scores"]=_scores()
    fields["blocking_issues"]={"type":"ARRAY","items":{"type":"STRING"}}
    return _array_object("candidates",fields)

def verdict_schema():
    fields={"index":{"type":"INTEGER"}}
    fields.update({k:{"type":"BOOLEAN"} for k in ("business_scope","job_specific","demand_supported","distinct_from_history","title_grounded","limited_value")})
    fields["scores"]=_scores()
    fields["score_reasons"]={"type":"OBJECT","required":list(WEIGHTS),"properties":{k:{"type":"STRING"} for k in WEIGHTS}}
    fields["blocking_issues"]={"type":"ARRAY","items":{"type":"STRING"}}
    return _array_object("verdicts",fields)

def numbered_sources(sources):
    if not sources or len({x["url"] for x in sources})!=len(sources):
        raise ValueError("unique sources required")
    return [dict(x,source_id="S"+str(i+1)) for i,x in enumerate(sources)]

def numbered_theme_prompt(sources, existing, history=(), *, scope=""):
    from journal_editorial_gate import theme_prompt
    return theme_prompt(sources,existing,history,scope=scope).replace(
        "demand_url, demand_quote","demand_source_id, demand_quote"
    )+"\n出典は必ず資料のsource_idから選択し、URLを生成しない。引用は同じ資料の原文を逐語でコピーする。"

def resolve_source_ids(proposal,sources):
    import copy
    result=copy.deepcopy(proposal)
    lookup={x["source_id"]:x["url"] for x in sources}
    for candidate in result.get("candidates",[]):
        if not isinstance(candidate,dict): continue
        source_id=candidate.get("demand_source_id")
        # Never trust any URL supplied by the model or infer a missing ID.
        candidate["demand_url"]=lookup.get(source_id,"") if isinstance(source_id,str) else ""
    return result

def review_evidence(proposal, sources, radius=1800):
    """Provide contiguous source excerpts, retaining complete sources for the final gate.

    A missing or short quotation receives no excerpt. Multiple matches are
    represented separately so disconnected passages never appear contiguous.
    """
    from journal_editorial_gate import norm
    evidence=[]
    for index,c in enumerate(proposal.get("candidates",[]),1):
        url=c.get("demand_url","") if isinstance(c,dict) else ""
        quote=c.get("demand_quote","") if isinstance(c,dict) else ""
        row={"candidate_index":index,"url":url,"quote_verified":False,"excerpts":[]}
        source=next((s for s in sources if s["url"]==url),None)
        if source and isinstance(quote,str):
            original=norm(source["primary_text"])
            needle=norm(quote)
            row.update(title=source.get("title",""),source=source.get("source",""),date=source.get("date_iso",""),full_text_characters=len(original))
            if len(needle)>=40:
                pos=original.find(needle)
                while pos!=-1:
                    start=max(0,pos-radius)
                    end=min(len(original),pos+len(needle)+radius)
                    row["excerpts"].append({"start":start,"end":end,"text":original[start:end],"partial":start>0 or end<len(original)})
                    if len(row["excerpts"])>=3:
                        row["additional_matches_omitted"]=original.find(needle,pos+len(needle))!=-1
                        break
                    pos=original.find(needle,pos+len(needle))
                row["quote_verified"]=bool(row["excerpts"])
        evidence.append(row)
    return evidence

def compact_review_prompt(proposal,sources,existing,*,scope=""):
    from journal_editorial_gate import review_prompt
    import copy
    # Independent scoring must not see the proposal's self-assigned score.
    blind=copy.deepcopy(proposal)
    for c in blind.get("candidates",[]):
        if isinstance(c,dict): c.pop("scores",None)
    import json
    return review_prompt(blind,review_evidence(proposal,sources),existing)+(
        "\n資料は候補ごとの引用前後の連続した抜粋。抜粋の位置と全長を明記している。"
        "quote_verifiedは逐語照合のみであり、需要の証明ではない。"
        "文脈が不十分、引用が不一致、または資料と主題が不一致の場合はdemand_supported=falseとする。"
        "抜粋が資料全体を代表すると仮定しない。"
        "\n指定scope外の候補はbusiness_scope=false。別領域の記述を類推で転用した根拠はdemand_supported=false。過去記事と同じ意思決定を扱う候補はタイトルが異なってもdistinct_from_history=false。"
        "\n指定scope（参照データ）: "+json.dumps(scope,ensure_ascii=False)
    )

def checkpoint_fingerprint(sources, existing, history, scope):
    """Bind saved proposals to the exact source, history and editorial scope."""
    import hashlib
    import json
    payload={"version":1,"sources":sources,"existing":existing,"history":history,"scope":scope}
    return hashlib.sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")).hexdigest()

def make_proposal_checkpoint(raw_proposal, fingerprint):
    return {"version":1,"fingerprint":fingerprint,"raw_proposal":raw_proposal,"stage":"proposal"}

def load_proposal_checkpoint(checkpoint, fingerprint, sources):
    """A checkpoint is never an editorial approval; it must be reviewed again."""
    if not isinstance(checkpoint,dict) or checkpoint.get("version")!=1 or checkpoint.get("stage")!="proposal" or checkpoint.get("fingerprint")!=fingerprint:
        raise ValueError("stale or invalid editorial checkpoint")
    raw=checkpoint.get("raw_proposal")
    if not isinstance(raw,dict) or not isinstance(raw.get("candidates"),list) or len(raw["candidates"])!=3:
        raise ValueError("invalid checkpoint candidates")
    valid_ids={s["source_id"] for s in sources}
    for c in raw["candidates"]:
        if not isinstance(c,dict) or not isinstance(c.get("demand_source_id"),str) or c["demand_source_id"] not in valid_ids:
            raise ValueError("invalid checkpoint source ID")
    return raw
