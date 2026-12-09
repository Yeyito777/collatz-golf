"""Builds the static site (index.html + records.json) from the records."""
import html
import json
import os

from claim import parse_k, tower_x

TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "index.html")


def constant_html(k_text):
    k = parse_k(k_text)
    if k >= 4 and k & (k - 1) == 0:
        e = k.bit_length() - 1
        return f"2<sup>2<sup>2<sup>{e}</sup></sup></sup>"
    return f"2<sup>2<sup>{k}</sup></sup>"


def x_text(x):
    return f"{x:.0f}" if abs(x - round(x)) < 1e-9 else f"{x:.3f}"


def build(records, site_dir, repo):
    rows = []
    for r in records["records"]:
        k = parse_k(r["k"])
        rows.append(dict(r, x=tower_x(k)))
    rows.sort(key=lambda r: (r["date"], -r["x"]))
    best = min(rows, key=lambda r: (r["x"], r["date"]))

    def links(r):
        out = []
        if r.get("pr"):
            out.append(f'<a href="{html.escape(r["pr_url"])}">#{int(r["pr"])}</a>')
        for l in r.get("links", []):
            out.append(f'<a href="{html.escape(l["url"])}">{html.escape(l["label"])}</a>')
        return " ".join(out)

    table = "\n".join(
        f'<tr><td>{html.escape(r["date"])}</td><td class="c">{constant_html(r["k"])}</td>'
        f'<td class="num">{x_text(r["x"])}</td><td>{html.escape(r["name"])}</td><td>{links(r)}</td></tr>'
        for r in reversed(rows))
    data = [{"date": r["date"], "x": r["x"], "name": r["name"], "k": r["k"]} for r in rows]
    with open(TEMPLATE) as f:
        page = f.read()
    page = (page.replace("@RECORD@", constant_html(best["k"]))
                .replace("@RECORD_X@", x_text(best["x"]))
                .replace("@RECORD_NAME@", html.escape(best["name"]))
                .replace("@RECORD_DATE@", html.escape(best["date"]))
                .replace("@ROWS@", table)
                .replace("@REPO@", html.escape(repo))
                .replace("@DATA@", json.dumps(data).replace("<", "\\u003c")))
    os.makedirs(site_dir, exist_ok=True)
    for name, content in (("index.html", page),
                          ("records.json", json.dumps(records, indent=1, ensure_ascii=False) + "\n")):
        tmp = os.path.join(site_dir, name + ".tmp")
        with open(tmp, "w") as f:
            f.write(content)
        os.chmod(tmp, 0o644)
        os.replace(tmp, os.path.join(site_dir, name))
