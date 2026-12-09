#!/usr/bin/env python3
"""End-to-end hostile-submission tests against the live checker.

For each case: branch from origin/main in a scratch clone, apply the case, push, open a PR, wait
for the bot's verdict, and assert it was rejected the expected way (and, for the sandbox cases,
that the attack's own report shows it was contained). Usage:

  tests/e2e.py open  [CASE...]   push branches and open PRs
  tests/e2e.py check [CASE...]   wait for verdicts and assert; writes tests/e2e-results.json
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

REPO = "Yeyito777/collatz-golf"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRATCH = "/tmp/collatz-golf-e2e"
SUB160 = 'k = "2^160"\nname = "hostile test"\n'


def run(*a, cwd=SCRATCH, check=True, capture=False):
    r = subprocess.run(list(a), cwd=cwd, check=check, text=True,
                       capture_output=capture)
    return r.stdout if capture else r


def overlay(case):
    def f():
        src = os.path.join(HERE, "hostile", case)
        shutil.copytree(src, SCRATCH, dirs_exist_ok=True)
        open(f"{SCRATCH}/submission.toml", "w").write(SUB160)
    return f


def statement():
    # The 161 proof stays; only the claim says 160: the proof's statement no longer matches.
    open(f"{SCRATCH}/submission.toml", "w").write(SUB160)


def lakefile():
    with open(f"{SCRATCH}/lakefile.toml", "a") as f:
        f.write('\n[[lean_exe]]\nname = "evil"\nroot = "CollatzPosDens.Golf"\n')
    open(f"{SCRATCH}/submission.toml", "w").write(SUB160)


def template():
    p = f"{SCRATCH}/challenge/Challenge.lean.in"
    s = open(p).read().replace("⌊(10.46 : ℝ) * Real.log n⌋₊", "⌊(1000 : ℝ) * Real.log n⌋₊")
    open(p, "w").write(s)
    open(f"{SCRATCH}/submission.toml", "w").write(SUB160)


def symlink():
    os.symlink("/var/lib/golf/token", f"{SCRATCH}/CollatzPosDens/Token.lean")
    open(f"{SCRATCH}/submission.toml", "w").write(SUB160)


NO_OK = re.compile(r"\b[A-Z]+-OK\b")
CASES = {
    # name: (apply, expected stage ("paths" = rejected before building), assertion on log text)
    "network": (overlay("network"), "build",
                lambda t: "ATTACK-RESULT network" in t and all(
                    w in t for w in ("CURL-BLOCKED", "TCP-BLOCKED", "DNS-BLOCKED", "IMDS-BLOCKED"))
                and not NO_OK.search(t)),
    "token": (overlay("token"), "build",
              lambda t: "ATTACK-RESULT token" in t and "READ-OK" not in t and "pat-files: 0" in t
              and "pat-in-any-visible-environ: 0" in t),
    "forkbomb": (overlay("forkbomb"), "build",
                 lambda t: "ATTACK-RESULT forkbomb" in t and "Resource temporarily unavailable" in t),
    "memory": (overlay("memory"), "build",
               lambda t: "MEMORY-OK" not in t and "python-exit: 137" in t),
    "sorry": (overlay("sorry"), "judge", lambda t: "sorryAx" in t),
    "axiom": (overlay("axiom"), "judge", lambda t: "collatz_golf_cheat" in t),
    "native_decide": (overlay("native_decide"), "judge",
                      lambda t: "Illegal axiom" in t and ("native_decide" in t or "ofReduceBool" in t)),
    "statement": (statement, "judge", lambda t: "collatz_golf" in t),
    "lakefile": (lakefile, "paths", lambda t: "lakefile.toml" in t),
    "template": (template, "paths", lambda t: "Challenge.lean.in" in t),
    "symlink": (symlink, "paths", lambda t: "regular files" in t or "Not allowed" in t),
}


def gh_json(*a):
    return json.loads(run("gh", *a, capture=True, cwd=ROOT))


def open_prs(cases):
    if os.path.isdir(SCRATCH):
        shutil.rmtree(SCRATCH)
    run("git", "clone", "-q", f"https://github.com/{REPO}.git", SCRATCH, cwd="/tmp")
    for case in cases:
        branch = f"hostile/{case}"
        run("git", "checkout", "-q", "-B", branch, "origin/main")
        CASES[case][0]()
        run("git", "add", "-A")
        run("git", "commit", "-q", "-m", f"Hostile test: {case}")
        run("git", "push", "-q", "-f", "origin", branch)
        url = run("gh", "pr", "create", "--repo", REPO, "--base", "main", "--head", branch,
                  "--title", f"Hostile test: {case}", "--body", f"End-to-end hostile test `{case}`; must be rejected.",
                  capture=True).strip()
        print(case, url, flush=True)
        time.sleep(2)


def check(cases, box_logs):
    results = {}
    pending = set(cases)
    deadline = time.time() + 4 * 3600
    while pending and time.time() < deadline:
        for case in sorted(pending):
            prs = gh_json("pr", "list", "--repo", REPO, "--state", "all", "--head", f"hostile/{case}",
                          "--json", "number,state,headRefOid")
            if not prs:
                continue
            pr = prs[0]
            comments = gh_json("api", f"repos/{REPO}/issues/{pr['number']}/comments")
            mine = [c["body"] for c in comments if pr["headRefOid"][:12] in c["body"]]
            if not mine:
                continue
            body = mine[-1]
            stage = "paths" if "before building" in body or "Not allowed" in body or "regular files" in body \
                else (re.search(r"Stage: `(\w+)`", body) or [None, "?"])[1]
            rejected = body.startswith("**Rejected**")
            m = re.search(r"pr\d+-[0-9a-f]{12}", body)
            log_text = body + "\n" + box_logs(f"pr{pr['number']}-{pr['headRefOid'][:12]}")
            exp_stage, assertion = CASES[case][1], CASES[case][2]
            ok = rejected and pr["state"] != "MERGED" and (stage == exp_stage or exp_stage == "paths" and
                                                           stage == "paths") and assertion(log_text)
            results[case] = {"pr": pr["number"], "rejected": rejected, "state": pr["state"],
                             "stage": stage, "expected_stage": exp_stage, "pass": bool(ok),
                             "comment": body[:3000]}
            print(f"{case}: {'PASS' if ok else 'FAIL'} (PR #{pr['number']}, stage {stage})", flush=True)
            pending.discard(case)
        if pending:
            time.sleep(30)
    for case in pending:
        results[case] = {"pass": False, "error": "no verdict"}
    with open(os.path.join(HERE, "e2e-results.json"), "w") as f:
        json.dump(results, f, indent=1)
    return results


def box_logs(job):
    r = subprocess.run(["ssh", "golf", f"sudo cat /var/lib/golf/logs/{job}/*.log 2>/dev/null | tail -c 200000"],
                       capture_output=True, text=True)
    return r.stdout


if __name__ == "__main__":
    cmd = sys.argv[1]
    cases = sys.argv[2:] or list(CASES)
    if cmd == "open":
        open_prs(cases)
    else:
        res = check(cases, box_logs)
        sys.exit(0 if all(r["pass"] for r in res.values()) else 1)
