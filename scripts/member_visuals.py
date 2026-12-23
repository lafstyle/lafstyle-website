"""Validate and render private journal visual specifications.

The current LIFF reader supports plain-text section bodies. These text
versions remain readable on narrow screens; structured data is retained
for a future graphical reader. No file or network operations.
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
import re

NUMBER = re.compile(r"-?(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,6})?\Z")
OPERATIONS = {"ratio", "percent", "difference", "sum"}
KINDS = {"bar_chart", "calculation", "analysis_table", "decision_flow", "checklist", "template"}

def check(ok, reason):
    if not ok:
        raise ValueError(reason)

def text(value, limit=160):
    check(isinstance(value,str) and bool(value.strip()) and len(value)<=limit
          and not any(ord(c)<32 for c in value), "visual_text")
    return value.strip()

def number(value):
    check(isinstance(value,str) and NUMBER.fullmatch(value) is not None,
          "visual_number")
    return Decimal(value)

def fmt(value):
    with localcontext() as ctx:
        ctx.prec=40
        result=value.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
    return format(result,"f").rstrip("0").rstrip(".") if result else "0"

def calculate(op, left, right):
    check(op in OPERATIONS,"visual_operation")
    a,b=number(left),number(right)
    with localcontext() as ctx:
        ctx.prec=40
        if op in {"ratio","percent"}:
            check(b>0 and a>=0,"visual_denominator")
            return a/b*(100 if op=="percent" else 1)
        return a-b if op=="difference" else a+b

def render_visual(v, headings, allowed_urls):
    check(isinstance(v,dict),"visual_schema")
    kind=v.get("kind")
    check(isinstance(kind,str) and kind in KINDS,"visual_kind")
    heading=text(v.get("heading"))
    check(heading in headings,"visual_heading")
    title=text(v.get("title"))
    out=["【"+title+"】"]
    normalized={"kind":kind,"heading":heading,"title":title}
    if kind in {"bar_chart","calculation"}:
        basis=v.get("basis")
        check(basis in ("hypothetical","verified"),"visual_basis")
        period=text(v.get("period"))
        unit=text(v.get("unit"),24)
        left_name=text(v.get("left_label"),60)
        right_name=text(v.get("right_label"),60)
        op=v.get("operation")
        check(isinstance(op,str) and op in OPERATIONS,"visual_operation")
        check(op!="percent" or unit=="%","visual_percent_unit")
        source=v.get("source")
        if basis=="verified":
            check(isinstance(source,str) and source in allowed_urls,"visual_source")
        else:
            check(source in (None,""),"visual_hypothetical_source")
        rows=v.get("rows")
        check(isinstance(rows,list) and (2 if kind=="bar_chart" else 1)<=len(rows)<=8,"visual_rows")
        results=[]
        labels=set()
        for row in rows:
            check(isinstance(row,dict),"visual_row")
            label=text(row.get("label"),60)
            check(label not in labels,"visual_duplicate")
            labels.add(label)
            a,b=row.get("left"),row.get("right")
            result=calculate(op,a,b)
            results.append({"label":label,"left":a,"right":b,"value":fmt(result),"_raw":result})
        if kind=="bar_chart":
            check(all(r["_raw"]>=0 for r in results),"visual_negative_bar")
        maximum=max(r["_raw"] for r in results)
        sign={"ratio":"÷","percent":"÷","difference":"−","sum":"＋"}[op]
        out.append("仮定の数値例（実績・業界平均ではありません）" if basis=="hypothetical" else "確認資料に基づく数値（要最終照合）")
        out.append("対象期間・条件："+period)
        out.append("計算式："+left_name+" "+sign+" "+right_name+(" × 100" if op=="percent" else "")+"（"+unit+"）")
        for row in results:
            out.append(row["label"]+"："+row["value"]+unit)
            out.append("  "+left_name+" "+row["left"]+" / "+right_name+" "+row["right"])
            if kind=="bar_chart":
                width=0 if maximum==0 else int((row["_raw"]/maximum*12).to_integral_value(rounding=ROUND_HALF_UP))
                out.append("  "+"■"*width+"□"*(12-width))
            del row["_raw"]
        if kind=="bar_chart":
            out.append("棒の長さはこの図の最大値を基準とした相対表示（最大12目盛）。")
        if basis=="verified": out.append("出典："+source)
        normalized.update(basis=basis,period=period,unit=unit,left_label=left_name,right_label=right_name,operation=op,source=source,rows=results)
    elif kind in {"analysis_table","template"}:
        cols=v.get("columns"); rows=v.get("rows")
        check(isinstance(cols,list) and 2<=len(cols)<=5,"visual_columns")
        cols=[text(c,40) for c in cols]
        check(len(set(cols))==len(cols),"visual_duplicate_column")
        check(isinstance(rows,list) and 2<=len(rows)<=10,"visual_rows")
        clean=[]
        for row in rows:
            check(isinstance(row,list) and len(row)==len(cols),"visual_row")
            cells=[text(c,120) for c in row]
            clean.append(cells)
            out.append("・"+cells[0])
            out.extend("  "+c+"："+cell for c,cell in zip(cols[1:],cells[1:]))
        normalized.update(columns=cols,rows=clean)
    elif kind=="decision_flow":
        steps=v.get("steps")
        check(isinstance(steps,list) and 2<=len(steps)<=7,"visual_steps")
        clean=[]
        for i,step in enumerate(steps,1):
            check(isinstance(step,dict),"visual_step")
            item={k:text(step.get(k),150) for k in ("question","yes","no")}
            clean.append(item)
            out.extend([str(i)+". "+item["question"],"  はい → "+item["yes"],"  いいえ → "+item["no"]])
        normalized["steps"]=clean
    else:
        items=v.get("items")
        check(isinstance(items,list) and 3<=len(items)<=12,"visual_items")
        items=[text(i,150) for i in items]
        check(len(set(items))==len(items),"visual_duplicate")
        out.extend("□ "+i for i in items)
        normalized["items"]=items
    normalized["text"]="\n".join(out)
    return normalized

def enrich_article(article, allowed_urls):
    specs=article.get("visuals")
    check(isinstance(specs,list) and 1<=len(specs)<=4,"visual_count")
    headings={s["heading"].strip() for s in article["sections"]}
    visuals=[render_visual(v,headings,allowed_urls) for v in specs]
    check(len({(v["heading"],v["title"]) for v in visuals})==len(visuals),"visual_duplicate_title")
    for section in article["sections"]:
        additions=[v["text"] for v in visuals if v["heading"]==section["heading"].strip()]
        if additions: section["body"]+="\n\n"+"\n\n".join(additions)
    article["visuals"]=visuals
    return article
