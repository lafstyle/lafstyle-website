"""Reduce redundant prompt context while preserving historical titles and evidence."""
import re
from journal_editorial_gate import FIELDS, WEIGHTS

def compact_history(existing):
    rows=[]
    for item in existing:
        title=item["title"]
        content=item.get("content","")
        # Keep the original leading context, not an invented summary.
        excerpt=re.sub(r"\s+"," ",content).strip()[:1400] if isinstance(content,str) else ""
        rows.append({"title":title,"content_excerpt":excerpt,"excerpt_is_partial":len(content)>1400 if isinstance(content,str) else False})
    return rows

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
