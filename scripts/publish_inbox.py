#!/usr/bin/env python3
"""Copy Claude research batches from a pushed branch into the inbox. Nothing else on that branch is used.
If someone else has published to the same file meanwhile, both sets of changes are kept."""
import json, re, subprocess, sys
from pathlib import Path
from update_events import ROOT, day, norm, valid_url

ALLOWED = re.compile(r"scout/inbox/claude-(hyperlocal|arts|auditor|requests)\.json")
MAX_BYTES, MAX_EVENTS = 300_000, 150
MARK = "Research-Commit: "  # the publishing workflow writes this in its commit message
GONE = object()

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

def row_key(x):
    """What makes two rows the same thing: an event, source, search, lesson, wish or checked page."""
    for fields in (("title", "venue"), ("id",), ("name",), ("query",), ("wish",), ("source", "area")):
        if x.get(fields[0]): return fields[0], *(norm(x.get(f, "")) for f in fields)
    return "row", json.dumps(x, sort_keys=True)

def combine(base, ours, theirs):
    """Three-way merge. A change made on one side is kept; if both changed the same detail, the newer push (theirs) wins."""
    if theirs == base or ours == theirs: return ours
    if ours == base: return theirs
    if isinstance(ours, dict) and isinstance(theirs, dict):
        old = base if isinstance(base, dict) else {}; out = {}
        for k in [*ours, *(k for k in theirs if k not in ours)]:
            v = combine(old.get(k, GONE), ours.get(k, GONE), theirs.get(k, GONE))
            if v is not GONE: out[k] = v
        return out
    rows = lambda v: {row_key(x): x for x in v if isinstance(x, dict)} if isinstance(v, list) else {}
    if isinstance(ours, list) and isinstance(theirs, list) and all(isinstance(x, dict) and row_key(x)[0] != "row" for x in ours + theirs):
        return list(combine(rows(base), rows(ours), rows(theirs)).values())
    return ours if theirs is GONE else theirs  # one side dropped it while the other updated it: keep it

def combine_batches(base, ours, theirs):
    out = combine(base, ours, theirs)
    if ours != base:
        out["researchedAt"] = max(ours["researchedAt"], theirs["researchedAt"])
        reports = [r for r in (ours.get("report"), theirs.get("report")) if r and r != base.get("report")]
        if reports: out["report"] = " ".join(dict.fromkeys(reports))
    return out

def ends(e):
    return max([str(e.get("date", "")), str(e.get("endDate") or ""), *(str(x.get("date", "")) for x in e.get("sessions") or [] if isinstance(x, dict))])

def add_to(current, new):
    """A batch marked "adds" holds only what one search found, from a researcher that can't edit files (search-only.md).
    It goes on top of the published file: finished events are dropped, and nothing else is lost."""
    out = {k: v for k, v in {**current, **new}.items() if k != "adds"}
    for k in ("events", "scores", "newSources", "preferences", "lessons", "withdraw"):
        rows = {row_key(x): x for x in current.get(k) or [] if isinstance(x, dict)}
        for x in new.get(k) or []:
            if isinstance(x, dict): rows[row_key(x)] = {**rows.get(row_key(x), {}), **x}
        out[k] = list(rows.values())
    listed = {row_key(e) for e in new.get("events") or [] if isinstance(e, dict)}
    out["withdraw"] = [w for w in out["withdraw"] if row_key(w) not in listed]
    out["events"] = [e for e in out["events"] if ends(e) >= new["researchedAt"]]
    for k in ("venues", "tuning"):
        old, more = current.get(k) or {}, new.get(k) if isinstance(new.get(k), dict) else {}
        out[k] = {**old, **{n: {**old[n], **v} if isinstance(v, dict) and isinstance(old.get(n), dict) else v for n, v in more.items()}}
    if "audit" not in new: out.pop("audit", None)  # an old audit must not be counted again under a new date
    return {k: v for k, v in out.items() if v != [] and v != {} or k in ("events", "coverage")}

def main(commit):
    git = lambda *args: subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout
    def show(ref, name):
        try: return json.loads(git("show", f"{ref}:{name}"))
        except (subprocess.CalledProcessError, ValueError): return {}
    def starting_point():
        """What this branch's author last saw: their own last published push, or else where the branch left main."""
        fork = git("merge-base", "HEAD", commit).strip()
        for sha in re.findall(rf"^{MARK}([0-9a-f]{{40}})$", git("log", "--format=%B", f"{fork}..HEAD"), re.M):
            if subprocess.run(["git", "merge-base", "--is-ancestor", sha, commit], cwd=ROOT, capture_output=True).returncode == 0: return sha
        return fork
    names = [n for n in git("ls-tree", "-r", "--name-only", commit, "scout/inbox").splitlines() if ALLOWED.fullmatch(n)]
    accepted, refused, start = 0, 0, starting_point()
    for name in names:
        text = git("show", f"{commit}:{name}")
        why = problem(name, text)
        if why:
            print(f"Refused {name}: {why}", file=sys.stderr); refused += 1; continue
        target = Path(ROOT / name); incoming, base = json.loads(text), show(start, name)
        if incoming == base: print(f"Unchanged {name}"); continue
        try: current = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
        except ValueError: current = {}
        if incoming["researchedAt"] < str(current.get("researchedAt", "")): print(f"Skipped {name}: older than the published copy"); continue
        if incoming.get("adds") is True:
            text = json.dumps(add_to(current, incoming), ensure_ascii=False, indent=1) + "\n"
            why = problem(name, text)
            if why:
                print(f"Refused {name}: added to the published file, {why}", file=sys.stderr); refused += 1; continue
        elif current and current != base:
            text = json.dumps(combine_batches(base, current, incoming), ensure_ascii=False, indent=1) + "\n"
            why = problem(name, text)
            if why:
                print(f"Refused {name}: combined with another run's update, {why}", file=sys.stderr); refused += 1; continue
            print(f"Combined {name} with an update published meanwhile")
        target.write_text(text, encoding="utf-8"); accepted += 1
    print(f"Accepted {accepted}, refused {refused}")
    return 1 if refused else 0

if __name__ == "__main__": sys.exit(main(sys.argv[1]))
