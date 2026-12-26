#!/usr/bin/env python3
"""Copy Claude research batches from a pushed branch into the inbox. Nothing else on that branch is used."""
import json, re, subprocess, sys
from pathlib import Path
from update_events import ROOT, day, valid_url

ALLOWED = re.compile(r"scout/inbox/claude-(hyperlocal|arts|auditor|requests)\.json")
MAX_BYTES, MAX_EVENTS = 300_000, 150

def problem(name, text):
    """Why a batch can't be accepted, or None. Event-level checks stay in the compiler."""
    if not ALLOWED.fullmatch(name): return "not a Claude research file"
    if len(text.encode()) > MAX_BYTES: return "too large"
    try: batch = json.loads(text)
    except ValueError as error: return f"not valid JSON: {error}"
    if not isinstance(batch, dict): return "not a research batch"
    if batch.get("worker") != "claude-" + ALLOWED.fullmatch(name).group(1): return "worker does not match the file name"
    try: day(batch["researchedAt"])
    except (KeyError, TypeError, ValueError): return "researchedAt must be a date"
    events = batch.get("events")
    if not isinstance(events, list) or len(events) > MAX_EVENTS: return "events must be a list of 150 or fewer"
    if not batch.get("coverage"): return "coverage is missing"
    for e in events:
        if not isinstance(e, dict) or not e.get("title") or not e.get("verifiedAt"): return "every event needs a title and verifiedAt"
        if not valid_url(e.get("url")) or not valid_url(e.get("sourceUrl")): return f"{e['title']}: needs https links"
    return None

def main(commit):
    git = lambda *args: subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout
    names = [n for n in git("ls-tree", "-r", "--name-only", commit, "scout/inbox").splitlines() if ALLOWED.fullmatch(n)]
    accepted, refused = 0, 0
    for name in names:
        text = git("show", f"{commit}:{name}")
        why = problem(name, text)
        if why:
            print(f"Refused {name}: {why}", file=sys.stderr); refused += 1; continue
        target = Path(ROOT / name)
        if target.exists():
            try: current = json.loads(target.read_text(encoding="utf-8")).get("researchedAt", "")
            except ValueError: current = ""
            if json.loads(text)["researchedAt"] < current: print(f"Skipped {name}: older than the published copy"); continue
        target.write_text(text, encoding="utf-8"); accepted += 1
    print(f"Accepted {accepted}, refused {refused}")
    return 1 if refused else 0

if __name__ == "__main__": sys.exit(main(sys.argv[1]))
