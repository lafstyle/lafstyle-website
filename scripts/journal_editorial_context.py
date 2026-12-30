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

def proposal_schema():
    fields={k:{"type":"STRING"} for k in FIELDS}
    fields["scores"]=_scores()
    fields["blocking_issues"]={"type":"ARRAY","items":{"type":"STRING"}}
    return _array_object("candidates",fields)

def verdict_schema():
    fields={"index":{"type":"INTEGER"}}
    fields.update({k:{"type":"BOOLEAN"} for k in ("business_scope","job_specific","demand_supported","distinct_from_history","title_grounded","limited_value")})
    fields["scores"]=_scores()
    fields["blocking_issues"]={"type":"ARRAY","items":{"type":"STRING"}}
    return _array_object("verdicts",fields)
