"""Compare public-site screenshots; no credentials or analytics data."""
from pathlib import Path
import argparse
import json
from PIL import Image, ImageChops

def compare(before, after, output):
    output.mkdir(parents=True,exist_ok=True)
    rows=[]
    for name in sorted({p.name for p in before.glob("*.png")} | {p.name for p in after.glob("*.png")}):
        a,b=before/name,after/name
        if not a.exists() or not b.exists():
            rows.append({"file":name,"status":"added" if b.exists() else "removed"})
            continue
        with Image.open(a) as im1, Image.open(b) as im2:
            im1,im2=im1.convert("RGB"),im2.convert("RGB")
            if im1.size!=im2.size:
                rows.append({"file":name,"status":"size_changed","before":im1.size,"after":im2.size})
                continue
            diff=ImageChops.difference(im1,im2)
            r,g,b=diff.split()
            mask=ImageChops.lighter(ImageChops.lighter(r,g),b).point(lambda n:255 if n>12 else 0)
            changed=mask.histogram()[255]
            ratio=changed/(im1.width*im1.height)
            status="review" if ratio>0.001 else "unchanged_with_tolerance"
            rows.append({"file":name,"status":status,"changed_fraction":round(ratio,6)})
            if status=="review":
                diff.save(output/("diff-"+name))
    (output/"visual-report.json").write_text(json.dumps(rows,indent=2))
    return rows

def self_test():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root=Path(td); a=root/"a"; b=root/"b"; o=root/"o"
        a.mkdir();b.mkdir()
        Image.new("RGB",(20,20),"white").save(a/"same.png")
        Image.new("RGB",(20,20),"white").save(b/"same.png")
        Image.new("RGB",(20,20),"white").save(a/"changed.png")
        Image.new("RGB",(20,20),"black").save(b/"changed.png")
        Image.new("RGB",(20,20),"white").save(a/"size.png")
        Image.new("RGB",(30,20),"white").save(b/"size.png")
        Image.new("RGB",(20,20),"white").save(b/"new.png")
        statuses={r["file"]:r["status"] for r in compare(a,b,o)}
        assert statuses=={"same.png":"unchanged_with_tolerance","changed.png":"review","size.png":"size_changed","new.png":"added"},statuses
        assert (o/"diff-changed.png").exists()
        print("PASS visual comparison fixtures")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--before",type=Path)
    p.add_argument("--after",type=Path)
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.self_test:self_test()
    else:
        rows=compare(a.before,a.after,a.output)
        if not rows:raise SystemExit("No screenshots to compare")
        for row in rows:print(row["status"],row["file"])
