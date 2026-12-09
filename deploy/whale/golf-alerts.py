#!/usr/bin/env python3
"""Whale-side alert poller for collatz-golf (the box holds no link back to whale).

Reads new lines of /var/lib/golf/events.jsonl on the box over `ssh golf` and messages the
Paramount conversation for: an accepted PR from anyone but the owner, checker/PR/poll/merge
errors, low disk, the bot not running, or the box unreachable for 3 polls in a row.
"""
import json
import os
import subprocess
import sys

CONV = os.environ.get("GOLF_ALERT_CONV", "1791667824123-k14mhj")
EXO = os.path.expanduser("~/Workspace/exocortex/external-tools/exo-cli/bin/exo")
STATE = os.path.expanduser("~/.local/state/collatz-golf-alerts.json")
OWNERS = {"Yeyito777"}
ALERT_KINDS = {"checker-error", "pr-error", "merge-failed", "poll-error", "disk-low"}


def load():
    try:
        with open(STATE) as f:
            return json.load(f)
    except FileNotFoundError:
        return {"offset": None, "ssh_fails": 0, "bot_down": False}


def save(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE + ".tmp", "w") as f:
        json.dump(st, f)
    os.replace(STATE + ".tmp", STATE)


def send(text):
    msg = "[collatz-golf alert] " + text
    r = subprocess.run([EXO, "send", "-c", CONV, "--detach", "--no-notify"], input=msg, text=True,
                       capture_output=True, timeout=60)
    if r.returncode != 0:  # e.g. already streaming: deliver after its turn
        subprocess.run([EXO, "queue", CONV, "--end"], input=msg, text=True, check=True, timeout=60)


def ssh(cmd):
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "golf", cmd],
                       capture_output=True, timeout=120)
    return r.returncode, r.stdout.decode(errors="replace")


def main():
    st = load()
    rc, out = ssh("systemctl is-active golfbot; sudo stat -c %s /var/lib/golf/events.jsonl 2>/dev/null || echo 0")
    if rc != 0:
        st["ssh_fails"] += 1
        if st["ssh_fails"] == 3:
            send("the box (ssh golf, collatz.yeyito.dev) has been unreachable for 3 polls (~15 min).")
        save(st)
        return
    if st["ssh_fails"] >= 3:
        send("the box is reachable again.")
    st["ssh_fails"] = 0
    lines = [l for l in out.splitlines() if l.strip() and not l.startswith("\x1b")]
    active, size = lines[0].strip(), int(lines[-1].strip())
    if active != "active" and not st["bot_down"]:
        send(f"golfbot is `{active}` on the box. Check `ssh golf sudo journalctl -u golfbot`.")
        st["bot_down"] = True
    elif active == "active" and st["bot_down"]:
        send("golfbot is running again.")
        st["bot_down"] = False
    if st["offset"] is None or size < st["offset"]:  # first run or log rotated: start at the end
        st["offset"] = size if st["offset"] is None else 0
    if size > st["offset"]:
        rc, new = ssh(f"sudo tail -c +{st['offset'] + 1} /var/lib/golf/events.jsonl | head -c {size - st['offset']}")
        if rc == 0:
            for line in new.splitlines():
                try:
                    ev = json.loads(line[line.index("{"):])
                except ValueError:
                    continue
                kind = ev.get("kind")
                if kind == "accepted" and ev.get("login") not in OWNERS:
                    send(f"outside PR accepted and merged: #{ev.get('pr')} by {ev.get('login')} "
                         f"({ev.get('name')}), K = {ev.get('k')}. {ev.get('url')}")
                elif kind in ALERT_KINDS:
                    pr = f" PR #{ev['pr']} ({ev.get('login')})" if ev.get("pr") else ""
                    send(f"{kind}{pr}: {ev.get('msg')}")
            st["offset"] = size
    save(st)


if __name__ == "__main__":
    sys.exit(main())
