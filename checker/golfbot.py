#!/usr/bin/python3 -I
"""collatz-golf bot: polls the repo's open PRs, checks each new head with golf-run, reports on the
PR, merges improvements and rebuilds the site. Runs as user `golf`, the only holder of the token."""
import base64
import datetime as dt
import json
import math
import os
import re
import shutil
import subprocess
import sys
import io
import tarfile
import time
import tomllib
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_gen  # noqa: E402
from claim import parse_k, render_k, tower_x  # noqa: E402

REPO = os.environ.get("GOLF_REPO", "Yeyito777/collatz-golf")
HOME = os.environ.get("GOLF_HOME", "/var/lib/golf")
TOKEN_FILE = f"{HOME}/token"
STATE_FILE = f"{HOME}/state.json"
RECORDS_FILE = f"{HOME}/records.json"
MIRROR = f"{HOME}/mirror.git"
JOBS = f"{HOME}/jobs"
SITE = os.environ.get("GOLF_SITE", "/srv/golf/site")
RUNNER = ["sudo", "-n", "/usr/local/sbin/golf-run"]
POLL_SECS = int(os.environ.get("GOLF_POLL_SECS", "60"))
CONTEXT = "collatz-golf"
PROOF_PATHS = ["CollatzPosDens", "CollatzPosDens.lean", "submission.toml"]
ALLOWED = re.compile(r"^(CollatzPosDens\.lean|CollatzPosDens/([A-Za-z0-9_][A-Za-z0-9_']*/)*[A-Za-z0-9_][A-Za-z0-9_']*\.lean|submission\.toml)$")
MAX_FILES = 5000
MAX_BYTES = 64 << 20
NAME_RE = re.compile(r"^[^\x00-\x1f<>&\"`\\\x7f]{1,48}$")
LINK_RE = re.compile(r"^https://[A-Za-z0-9.-]+(/[A-Za-z0-9._~:/?#@!$&'()*+,;=%-]*)?$")
EVENTS = f"{HOME}/events.jsonl"
LOGS = f"{HOME}/logs"
OWNERS = {"Yeyito777"}               # exempt from the per-author limits
AUTHOR_BUILDS_PER_DAY = 3            # full sandbox checks per author per rolling 24 h
AUTHOR_PRS_PER_DAY = 10              # any processing (incl. cheap rejections) per author per 24 h
MAX_PENDING = 20                     # unchecked PR heads waiting; beyond this new ones are turned away
AUTHOR_PENDING = 2                   # waiting heads per author
MIN_FREE_GB = 15                     # don't start a job below this much free disk
MAX_HEAD_REPO_KB = 500_000           # refuse to fetch PRs from forks bigger than this
KEEP_LOGS = 300
DAY = 86400


def log(*a):
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), *a, flush=True)


def event(kind, **kw):
    """Append to the event log that whale's poller turns into alerts."""
    with open(EVENTS, "a") as f:
        f.write(json.dumps({"t": time.time(), "kind": kind, **kw}) + "\n")


def token():
    with open(TOKEN_FILE) as f:
        return f.read().strip()


def redact(text):
    t = token()
    return text.replace(t, "[redacted]") if t else text


# ---------- GitHub ----------

def gh(method, path, body=None, ok=(200, 201, 204)):
    req = urllib.request.Request(f"https://api.github.com{path}", method=method)
    req.add_header("Authorization", f"Bearer {token()}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "collatz-golf-bot")
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data, timeout=60) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            payload = json.loads(raw)
        except Exception:  # noqa: BLE001
            payload = {"message": raw[:500].decode(errors="replace")}
        if e.code in ok:
            return e.code, payload
        return e.code, payload


def set_status(sha, state, desc):
    gh("POST", f"/repos/{REPO}/statuses/{sha}",
       {"state": state, "context": CONTEXT, "description": desc[:140],
        "target_url": "https://collatz.yeyito.dev/"})


def comment(n, body):
    gh("POST", f"/repos/{REPO}/issues/{n}/comments", {"body": body[:60000]})


# ---------- git ----------

def git(*args, check=True, text=True, input=None):
    env = {"PATH": "/usr/bin:/bin", "HOME": HOME, "GIT_TERMINAL_PROMPT": "0", "LANG": "C.UTF-8"}
    r = subprocess.run(["git", "--git-dir", MIRROR, *args], capture_output=True, text=text, env=env,
                       input=input)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {redact(r.stderr if text else r.stderr.decode())[:500]}")
    return r.stdout


def fetch(*refspecs):
    if not os.path.isdir(MIRROR):
        subprocess.run(["git", "init", "-q", "--bare", MIRROR], check=True)
    helper = f"!f() {{ echo username=x-access-token; echo password=$(cat {TOKEN_FILE}); }}; f"
    git("-c", "credential.helper=", "-c", f"credential.helper={helper}", "fetch", "-q", "--no-tags",
        "--force", f"https://github.com/{REPO}.git", *refspecs)


def drop_pr_ref(n):
    git("update-ref", "-d", f"refs/pr/{n}", check=False)
    git("gc", "--prune=now", "--quiet", check=False)


def prune_logs():
    try:
        dirs = sorted((os.path.getmtime(f"{LOGS}/{d}"), d) for d in os.listdir(LOGS))
    except FileNotFoundError:
        return
    for _, d in dirs[:-KEEP_LOGS]:
        shutil.rmtree(f"{LOGS}/{d}", ignore_errors=True)


def tree_id(commit, path):
    out = git("rev-parse", "-q", "--verify", f"{commit}:{path}", check=False).strip()
    return out or None


def proof_trees(commit):
    return [tree_id(commit, p) for p in PROOF_PATHS]


# ---------- state ----------

def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1)
    os.replace(tmp, path)


def current_record(records):
    best = None
    for r in records["records"]:
        k = parse_k(r["k"])
        if best is None or k < best[0]:
            best = (k, r)
    return best


def rebuild_site():
    records = load(RECORDS_FILE, None)
    if records is None:
        return
    site_gen.build(records, SITE, REPO)


# ---------- checking ----------

class Reject(Exception):
    pass


def validate(pr, main_sha, head_sha, record_k):
    base = git("merge-base", main_sha, head_sha).strip()
    if proof_trees(base) != proof_trees(main_sha):
        raise Reject("The record on `main` changed after this branch was made. Merge `main` into it and push again.")
    changed = git("diff", "--name-only", "--no-renames", "-z", base, head_sha).split("\0")
    changed = [c for c in changed if c]
    bad = [c for c in changed if not ALLOWED.match(c)]
    if bad:
        raise Reject("Only `CollatzPosDens.lean`, `.lean` files under `CollatzPosDens/` and `submission.toml` "
                     "may change. Not allowed: " + ", ".join(f"`{b}`" for b in bad[:20]))
    if "submission.toml" not in changed:
        raise Reject("Update `submission.toml` with your claim.")
    entries = git("ls-tree", "-r", "-l", "-z", "--full-tree", head_sha, "--", "CollatzPosDens",
                  "CollatzPosDens.lean").split("\0")
    entries = [e for e in entries if e]
    total = 0
    for e in entries:
        meta, path = e.split("\t", 1)
        mode, typ, _obj, size = meta.split()
        if mode != "100644" or typ != "blob":
            raise Reject(f"`{path}`: only regular files are allowed (mode {mode}).")
        if not ALLOWED.match(path):
            raise Reject(f"`{path}`: not an allowed path.")
        total += int(size)
    if len(entries) > MAX_FILES or total > MAX_BYTES:
        raise Reject(f"Too large: {len(entries)} files, {total} bytes (limits {MAX_FILES}, {MAX_BYTES}).")
    raw = git("cat-file", "blob", f"{head_sha}:submission.toml", text=False)
    if len(raw) > 4096:
        raise Reject("`submission.toml` is too large.")
    try:
        sub = tomllib.loads(raw.decode("utf-8"))
    except Exception as e:  # noqa: BLE001
        raise Reject(f"`submission.toml` does not parse: {e}")
    k_text, name, link = sub.get("k"), sub.get("name"), sub.get("link", "")
    if set(sub) - {"k", "name", "link"}:
        raise Reject("`submission.toml` may only have `k`, `name` and `link`.")
    if not isinstance(k_text, str):
        raise Reject("`k` must be a string such as `\"2^160\"` or `\"1234567\"`.")
    try:
        k = parse_k(k_text)
    except ValueError as e:
        raise Reject(f"`k`: {e}")
    if not isinstance(name, str) or not NAME_RE.match(name) or name.strip() != name:
        raise Reject("`name` must be 1–48 characters without `<>&\"` or backslashes.")
    if not isinstance(link, str) or (link and (len(link) > 200 or not LINK_RE.match(link))):
        raise Reject("`link` must be an https URL (or left out).")
    if k >= record_k:
        raise Reject(f"The claim K = {render_k(k)} does not beat the record K = {render_k(record_k)}.")
    return {"k": k, "k_text": k_text, "name": name, "link": link}


def stage(job, head_sha, k):
    d = f"{JOBS}/{job}"
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(f"{d}/src")
    tar = git("archive", "--format=tar", head_sha, "--", "CollatzPosDens", "CollatzPosDens.lean", text=False)
    with tarfile.open(fileobj=io.BytesIO(tar)) as tf:
        for m in tf.getmembers():
            if not (m.isdir() or m.isreg()):
                raise Reject(f"`{m.name}`: only regular files are allowed.")
        tf.extractall(f"{d}/src", filter="data")
    with open(f"{d}/k", "w") as f:
        f.write(render_k(k))
    os.chmod(d, 0o755)
    return d


def runner(cmd, job, timeout=None):
    return subprocess.run(RUNNER + [cmd, job], capture_output=True, text=True, timeout=timeout)


def fence(text):
    longest = max((len(m) for m in re.findall(r"`+", text)), default=0)
    f = "`" * max(3, longest + 1)
    return f"{f}text\n{text}\n{f}"


def log_tail(path, lines=60):
    try:
        with open(path, errors="replace") as f:
            content = f.read()
    except FileNotFoundError:
        return ""
    keep = content.splitlines()
    # Lake prints every built module; the interesting part is errors and the end.
    errs = [l for l in keep if re.search(r"\berror\b|✖|uncaught|killed|Killed|timeout|denied|exited", l)]
    if len(keep) <= lines or not errs:
        out = keep[-lines:]
    else:
        out = errs[-25:] + ["…"] + keep[-lines:]
    return redact("\n".join(out))[-15000:]


def fmt_secs(s):
    s = int(s or 0)
    return f"{s // 60} min {s % 60} s" if s >= 60 else f"{s} s"


def process(pr, state, records):
    n, head_sha = pr["number"], pr["head"]["sha"]
    job = f"pr{n}-{head_sha[:12]}"
    login = pr["user"]["login"]
    log(f"PR #{n} {head_sha[:12]} by {login}: start")
    stamp(state, "attempts", login)
    head_repo = pr["head"].get("repo") or {}
    if head_repo.get("size", 0) > MAX_HEAD_REPO_KB:
        comment(n, f"**Rejected** (`{head_sha[:12]}`): the source repository is too large to fetch.")
        set_status(head_sha, "failure", "rejected: source repository too large")
        state["seen"][head_sha] = {"pr": n, "verdict": "rejected", "reason": "head repo too large"}
        return
    set_status(head_sha, "pending", "checking")
    # Fork or not, the head is fetched from the base repo's refs/pull/N/head: data only, never run here.
    fetch("+refs/heads/main:refs/heads/main", f"+refs/pull/{n}/head:refs/pr/{n}")
    try:
        _process_fetched(pr, n, head_sha, login, state, records)
    finally:
        drop_pr_ref(n)
        prune_logs()


def stamp(state, key, login):
    state.setdefault(key, {}).setdefault(login, []).append(time.time())


def recent(state, key, login):
    now = time.time()
    lst = [t for t in state.get(key, {}).get(login, []) if now - t < DAY]
    state.setdefault(key, {})[login] = lst
    return lst


def _process_fetched(pr, n, head_sha, login, state, records):
    job = f"pr{n}-{head_sha[:12]}"
    main_sha = git("rev-parse", "refs/heads/main").strip()
    if git("rev-parse", f"refs/pr/{n}").strip() != head_sha:
        log(f"PR #{n}: head moved, skip")
        return
    record_k, record = current_record(records)
    result = {"pr": n, "sha": head_sha, "when": time.time()}
    try:
        claim = validate(pr, main_sha, head_sha, record_k)
        stage(job, head_sha, claim["k"])
    except Reject as e:
        result.update(verdict="rejected", reason=str(e))
        set_status(head_sha, "failure", "rejected before building")
        comment(n, f"**Rejected** (`{head_sha[:12]}`)\n\n{e}")
        state["seen"][head_sha] = result
        return

    stamp(state, "builds", login)
    r = runner("check", job, timeout=6 * 3600)
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        res = {"ok": False, "stage": "runner", "message": "runner failed", "checker_error": True}
        log("runner stderr:", r.stderr[-2000:])
    out = f"{LOGS}/{job}"
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(LOGS, exist_ok=True)
    if os.path.isdir(f"{JOBS}/{job}/out"):
        shutil.move(f"{JOBS}/{job}/out", out)
    shutil.rmtree(f"{JOBS}/{job}", ignore_errors=True)
    secs = res.get("secs", {})
    timing = ", ".join(f"{k} {fmt_secs(v)}" for k, v in secs.items())
    x = tower_x(claim["k"])
    head = f"K = `{render_k(claim['k'])}` (tower exponent {x:.3f})"
    if not res.get("ok"):
        stage_name = res.get("stage") or "?"
        logname = {"build": "build.log", "export": "export.log", "judge": "judge.log"}.get(stage_name, "build.log")
        tail = log_tail(f"{out}/{logname}")
        if res.get("checker_error"):
            body = (f"**Checker error** (`{head_sha[:12]}`): {res.get('message')}. "
                    "This is a problem on our side; the PR will be rechecked.\n")
            set_status(head_sha, "error", "checker error")
            comment(n, body)
            log(f"PR #{n}: checker error {res.get('message')}")
            event("checker-error", pr=n, login=login, msg=res.get("message"))
            runner("clean", job)
            tries = state.setdefault("errors", {}).get(head_sha, 0) + 1
            state["errors"][head_sha] = tries
            if tries >= 3:  # give up on this commit until a new push
                state["seen"][head_sha] = dict(result, verdict="checker-error", reason=res.get("message"))
            return
        body = (f"**Rejected** (`{head_sha[:12]}`): {res.get('message')}.\n\n{head}\n\n"
                f"Stage: `{stage_name}`. Time: {timing}.\n\n<details><summary>{logname} (tail)</summary>\n\n"
                f"{fence(tail)}\n\n</details>\n")
        comment(n, body)
        set_status(head_sha, "failure", f"rejected at {stage_name}")
        result.update(verdict="rejected", reason=res.get("message"), stage=stage_name)
        state["seen"][head_sha] = result
        runner("clean", job)
        log(f"PR #{n}: rejected at {stage_name}")
        return

    # Accepted. Merge only if the record on main is still the one this was checked against.
    fetch("+refs/heads/main:refs/heads/main")
    main_now = git("rev-parse", "refs/heads/main").strip()
    if proof_trees(main_now) != proof_trees(main_sha):
        comment(n, f"**Passed** (`{head_sha[:12]}`), but `main` changed meanwhile. Merge `main` and push again.")
        set_status(head_sha, "failure", "passed but main moved")
        runner("clean", job)
        state["seen"][head_sha] = dict(result, verdict="stale")
        return
    set_status(head_sha, "success", f"accepted: K = {render_k(claim['k'])}")
    code, resp = gh("PUT", f"/repos/{REPO}/pulls/{n}/merge",
                    {"sha": head_sha, "merge_method": "squash",
                     "commit_title": f"Record K = {render_k(claim['k'])}: {claim['name']} (#{n})"})
    if code != 200:
        comment(n, f"**Passed** (`{head_sha[:12]}`), {head}, but merging failed: {resp.get('message')}.")
        runner("clean", job)
        state["seen"][head_sha] = dict(result, verdict="passed-unmerged")
        log(f"PR #{n}: merge failed {code} {resp}")
        event("merge-failed", pr=n, login=login, msg=f"{code} {resp.get('message')}")
        return
    merge_sha = resp.get("sha")
    runner("promote", job)
    runner("clean", job)
    entry = {"k": claim["k_text"], "x": round(x, 6), "name": claim["name"], "login": login,
             "date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
             "pr": n, "pr_url": pr["html_url"], "commit": merge_sha}
    if claim["link"]:
        entry["links"] = [{"label": "link", "url": claim["link"]}]
    records["records"].append(entry)
    save(RECORDS_FILE, records)
    push_records(records, n)
    rebuild_site()
    comment(n, f"**Accepted and merged** (`{head_sha[:12]}`). New record: {head}.\n\nTime: {timing}.")
    state["seen"][head_sha] = dict(result, verdict="accepted", merge=merge_sha)
    log(f"PR #{n}: accepted, merged {merge_sha}")
    event("accepted", pr=n, login=login, name=claim["name"], k=render_k(claim["k"]), url=pr["html_url"])


def push_records(records, n):
    content = json.dumps(records, indent=1, ensure_ascii=False) + "\n"
    code, cur = gh("GET", f"/repos/{REPO}/contents/records.json?ref=main")
    body = {"message": f"records: #{n}", "branch": "main",
            "content": base64.b64encode(content.encode()).decode()}
    if code == 200:
        body["sha"] = cur["sha"]
    code, resp = gh("PUT", f"/repos/{REPO}/contents/records.json", body)
    if code not in (200, 201):
        log("records push failed", code, resp)


def list_open_prs():
    prs = []
    for page in (1, 2, 3):
        code, batch = gh("GET", f"/repos/{REPO}/pulls?state=open&base=main&sort=created&direction=asc"
                                f"&per_page=100&page={page}")
        if code != 200:
            raise RuntimeError(f"list PRs failed: {code} {batch}")
        prs += batch
        if len(batch) < 100:
            break
    return prs


def poll(state, records):
    """Check at most one PR per call: one job at a time, fair across authors, bounded queue."""
    prs = list_open_prs()
    pending = [pr for pr in prs if pr["head"]["sha"] not in state["seen"]]
    notified = state.setdefault("notified", {})
    # Bounded queue: at most AUTHOR_PENDING waiting heads per author and MAX_PENDING in total
    # (oldest first). The rest are turned away; a later push re-enters.
    kept, per_author = [], {}
    for pr in pending:
        sha, login = pr["head"]["sha"], pr["user"]["login"]
        mine = per_author.get(login, 0)
        if login in OWNERS or (mine < AUTHOR_PENDING and len(kept) < MAX_PENDING):
            kept.append(pr)
            per_author[login] = mine + 1
            continue
        why = (f"you already have {AUTHOR_PENDING} PRs waiting" if mine >= AUTHOR_PENDING
               else "the queue is full")
        comment(pr["number"], f"**Not checked** (`{sha[:12]}`): {why}. Push again later.")
        set_status(sha, "failure", f"not checked: {why}")
        state["seen"][sha] = {"pr": pr["number"], "verdict": "turned-away", "reason": why}
    pending = kept

    ready = []
    for pos, pr in enumerate(pending):
        sha, login = pr["head"]["sha"], pr["user"]["login"]
        limited = login not in OWNERS and (len(recent(state, "builds", login)) >= AUTHOR_BUILDS_PER_DAY
                                           or len(recent(state, "attempts", login)) >= AUTHOR_PRS_PER_DAY)
        if limited:
            if notified.get(sha) != "limited":
                oldest = min(recent(state, "builds", login) + recent(state, "attempts", login))
                when = time.strftime("%H:%M UTC", time.gmtime(oldest + DAY))
                set_status(sha, "pending", f"rate limited: {login} has used today's checks; next after {when}")
                notified[sha] = "limited"
            continue
        ready.append(pr)
        if notified.get(sha) is None:
            set_status(sha, "pending", "queued")
            notified[sha] = "queued"
    for sha in list(notified):
        if sha in state["seen"]:
            del notified[sha]
    if not ready:
        return

    free_gb = shutil.disk_usage("/").free / 2**30
    if free_gb < MIN_FREE_GB:
        if time.time() - state.get("disk_alert", 0) > 3600:
            event("disk-low", msg=f"{free_gb:.1f} GB free; checks paused")
            state["disk_alert"] = time.time()
        log(f"disk low ({free_gb:.1f} GB): not starting a job")
        return

    # Fairness: the author with the fewest checks in the last day goes first, then the oldest PR.
    pr = min(ready, key=lambda p: (len(recent(state, "builds", p["user"]["login"])), p["created_at"]))
    sha = pr["head"]["sha"]
    try:
        process(pr, state, records)
    except Exception as e:  # noqa: BLE001
        msg = redact(str(e))[:500]
        log(f"PR #{pr['number']}: error {msg}")
        tries = state.setdefault("exc", {}).get(sha, 0) + 1
        state["exc"][sha] = tries
        if tries >= 3:
            state["seen"][sha] = {"pr": pr["number"], "verdict": "error", "reason": msg}
            set_status(sha, "error", "checker error")
            comment(pr["number"], f"**Checker error** (`{sha[:12]}`). Not retried; push again to retry.")
            event("pr-error", pr=pr["number"], login=pr["user"]["login"], msg=msg)


def main():
    os.makedirs(JOBS, exist_ok=True)
    state = load(STATE_FILE, {"seen": {}})
    records = load(RECORDS_FILE, None)
    if records is None:
        sys.exit("no records.json: seed it from the repo first")
    for job in os.listdir(JOBS):  # leftovers from a restart
        runner("clean", job)
        shutil.rmtree(f"{JOBS}/{job}", ignore_errors=True)
    rebuild_site()
    event("started")
    once = "--once" in sys.argv
    while True:
        try:
            poll(state, records)
        except Exception as e:  # noqa: BLE001
            msg = redact(str(e))[:500]
            log("poll error", msg)
            if time.time() - state.get("poll_alert", 0) > 1800:
                event("poll-error", msg=msg)
                state["poll_alert"] = time.time()
        save(STATE_FILE, state)
        if once:
            break
        time.sleep(POLL_SECS)


if __name__ == "__main__":
    main()
