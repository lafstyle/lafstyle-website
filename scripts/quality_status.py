"""Read-only CI status digest; no log or secret export."""
import json, os, sys
from urllib.request import Request, urlopen
from datetime import datetime, timezone

WORKFLOWS = {
    "uptime.yml": 36,
    "production-seo-smoke.yml": 192,
    "site-quality-check.yml": None,
    "journal-search-console-test.yml": None,
    "conversion-measurement-check.yml": None,
}
def classify(run, max_hours, now):
    if not run:
        return "MISSING"
    if run["status"] != "completed":
        return "RUNNING"
    if run.get("conclusion") != "success":
        return str(run.get("conclusion") or "UNKNOWN").upper()
    age=(now-datetime.fromisoformat(run["created_at"].replace("Z","+00:00"))).total_seconds()/3600
    return "STALE" if max_hours and age>max_hours else "PASS"

def main():
    if "--self-test" in sys.argv:
        now=datetime(2027,1,1,tzinfo=timezone.utc)
        run={"status":"completed","conclusion":"success","created_at":"2026-12-30T00:00:00Z"}
        assert classify(run,36,now)=="STALE"
        assert classify(run,None,now)=="PASS"
        assert classify(None,36,now)=="MISSING"
        assert classify(dict(run,conclusion="failure"),36,now)=="FAILURE"
        assert classify(dict(run,status="in_progress"),36,now)=="RUNNING"
        print("PASS status classifier")
        return
    repo=os.environ["GITHUB_REPOSITORY"]
    now=datetime.now(timezone.utc)
    rows=["## LaFS operational status","",f"UTC: {now.isoformat()}","","| Workflow | Latest main run | Status |","|---|---|---|"]
    problems=[]
    for name,max_hours in WORKFLOWS.items():
        url=f"https://api.github.com/repos/{repo}/actions/workflows/{name}/runs?branch=main&per_page=1"
        try:
            req=Request(url,headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json"})
            with urlopen(req,timeout=15) as res:
                runs=json.load(res)["workflow_runs"]
            run=runs[0] if runs else None
            status=classify(run,max_hours,now)
            link=f"[{run['id']}](https://github.com/{repo}/actions/runs/{run['id']})" if run else "-"
            if status not in ("PASS","RUNNING"):
                problems.append(name+": "+status)
        except Exception as exc:
            status="API ERROR ("+type(exc).__name__+")"
            link="-"
            problems.append(name+": "+status)
        rows.append(f"| {name} | {link} | {status} |")
    rows.extend(["","Investigate only non-PASS items. RUNNING is not a completed result.","This digest does not replace commit-specific release checks."])
    report="\n".join(rows)+"\n"
    print(report)
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:f.write(report)
    # Advisory: avoid duplicate alerts from existing failed workflows.
if __name__=="__main__":main()
