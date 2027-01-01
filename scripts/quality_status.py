"""Read-only CI digest; report failed job/step metadata, not raw logs."""
import json, os, sys, re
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

def api(repo, endpoint):
    url=f"https://api.github.com/repos/{repo}/actions/{endpoint}"
    req=Request(url,headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json"})
    with urlopen(req,timeout=15) as res:
        return json.load(res)

def safe_label(value):
    # Only job/step names, never raw logs, request bodies or exception messages.
    return re.sub(r"[^a-zA-Z0-9 _./():-]", "?", str(value))[:160]

def failed_steps(jobs):
    rows=[]
    for job in jobs:
        if job.get("conclusion") not in ("failure","timed_out","cancelled","action_required","startup_failure"):
            continue
        steps=[s for s in job.get("steps",[]) if s.get("conclusion") in ("failure","timed_out","cancelled","action_required","startup_failure")]
        rows.append((int(job["id"]),safe_label(job.get("name","job")),[(int(s["number"]),safe_label(s.get("name","step")),safe_label(s["conclusion"])) for s in steps]))
    return rows

def main():
    if "--self-test" in sys.argv:
        now=datetime(2027,1,1,tzinfo=timezone.utc)
        run={"status":"completed","conclusion":"success","created_at":"2026-12-30T00:00:00Z"}
        assert classify(run,36,now)=="STALE"
        assert classify(run,None,now)=="PASS"
        assert classify(None,36,now)=="MISSING"
        assert classify(dict(run,conclusion="failure"),36,now)=="FAILURE"
        assert classify(dict(run,status="in_progress"),36,now)=="RUNNING"
        failed=failed_steps([{"id":42,"name":"browser","conclusion":"failure","steps":[{"number":4,"name":"Test checked-out site","conclusion":"failure"},{"number":5,"name":"Save evidence","conclusion":"success"}]},{"id":43,"conclusion":"success"}])
        assert failed==[(42,"browser",[(4,"Test checked-out site","failure")])]
        assert safe_label("<script>")=="?script?"
        print("PASS status classifier and failed step extraction")
        return
    repo=os.environ["GITHUB_REPOSITORY"]
    now=datetime.now(timezone.utc)
    rows=["## LaFS operational status","",f"UTC: {now.isoformat()}","","| Workflow | Latest main run | Status |","|---|---|---|"]
    problems=[]
    details=[]
    for name,max_hours in WORKFLOWS.items():
        try:
            runs=api(repo,f"workflows/{name}/runs?branch=main&per_page=1")["workflow_runs"]
            run=runs[0] if runs else None
            status=classify(run,max_hours,now)
            link=f"[{run['id']}](https://github.com/{repo}/actions/runs/{run['id']})" if run else "-"
            if status not in ("PASS","RUNNING"):
                problems.append(name+": "+status)
                if run and status not in ("STALE","MISSING"):
                    try:
                        jobs=api(repo,f"runs/{run['id']}/jobs?per_page=100")["jobs"]
                        for jid,label,steps in failed_steps(jobs):
                            details.append(f"- {name}: [{label}](https://github.com/{repo}/actions/runs/{run['id']}/job/{jid})")
                            details.extend(f"  - Step {number}: {step} ({result})" for number,step,result in steps)
                    except Exception:
                        details.append(f"- {name}: failed job metadata unavailable; open run link.")
        except Exception as exc:
            status="API ERROR ("+type(exc).__name__+")"
            link="-"
            problems.append(name+": "+status)
        rows.append(f"| {name} | {link} | {status} |")
    rows.extend(["","Investigate only non-PASS items. RUNNING is not a completed result.","This digest does not replace commit-specific release checks."])
    rows.extend(["","### Exceptions"]+([f"- {p}" for p in problems] or ["- None"])+details+["","Only failed step metadata is extracted; use the linked job to inspect exact traceback."])
    report="\n".join(rows)+"\n"
    print(report)
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:f.write(report)
    # Advisory: avoid duplicate alerts from existing failed workflows.
if __name__=="__main__":main()
