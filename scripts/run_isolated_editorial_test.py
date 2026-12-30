"""Run the existing generator in a bounded, read-only test environment."""
import os
import json
import runpy
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit
import journal_http

LIMIT = 5
calls = 0
original_open = urllib.request.urlopen

def bounded_open(req, *args, **kwargs):
    global calls
    url = req.full_url if isinstance(req, urllib.request.Request) else str(req)
    host = urlsplit(url).hostname
    if host == "generativelanguage.googleapis.com":
        if calls >= LIMIT:
            raise RuntimeError("Editorial test API request ceiling reached")
        calls += 1
        print("EDITORIAL_TEST_API_REQUEST", calls, "of", LIMIT, flush=True)
    return original_open(req, *args, **kwargs)

def one_attempt(req, timeout=120):
    with bounded_open(req, timeout=timeout) as response:
        return json.load(response)

def main():
    if not (os.getenv("GITHUB_ACTIONS") == "true" and
            os.getenv("GITHUB_REPOSITORY") == "lafstyle/lafstyle-website" and
            os.getenv("GITHUB_REF") == "refs/heads/editorial-jtbd-review" and
            os.getenv("LAFS_ISOLATED_EDITORIAL_TEST") == "1"):
        raise SystemExit("isolated_runtime_required")
    if not os.getenv("GEMINI_API_KEY"):
        raise SystemExit("missing_api_key")
    if not Path("journal-history.json").is_file():
        raise SystemExit("history_required")
    original_history = Path("journal-history.json").read_bytes()
    # Do not run the production workflow or its history-writing commands.
    urllib.request.urlopen = bounded_open
    journal_http.fetch_json = one_attempt
    try:
        runpy.run_path(str(Path(__file__).with_name("generate_column.py")), run_name="__main__")
    finally:
        urllib.request.urlopen = original_open
        unchanged = Path("journal-history.json").read_bytes() == original_history
        Path("editorial-test-budget.json").write_text(json.dumps({
            "api_requests_attempted":calls,"api_request_limit":LIMIT,
            "local_history_unchanged":unchanged,"publication_requested":False,
            "line_delivery_requested":False},indent=2))
        if not unchanged:
            raise RuntimeError("history_changed_during_test")

if __name__ == "__main__":
    main()
