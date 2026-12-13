#!/usr/bin/env python3
"""
Build the review pages the user approves from. Each run writes a folder with
index.html plus pictures and prints the file list for publish_files.

Catalog review (after plan_update.py and fetch_images.py):
  python3 build_review.py catalog --plan tmp/updates/cc_2026.json --out <scratch>/review-2026

Photo review (after researching pictures for coins on a placeholder):
  python3 build_review.py photos --candidates <scratch>/photos-2026.json --out <scratch>/photos-2026

candidates JSON:
  {"year": "2026",
   "coins": [{"id": "...", "country": "...", "feature": "...",
              "picture": "<path to the cropped 540x540 JPG, or null if none found>",
              "check": "Reads MONACO, COMTÉ DE CARLADÈS, 2025.",
              "source_name": "European Commission coin page", "source_url": "https://...",
              "oj_ref": "C/2025/3843", "oj_url": "https://...",
              "searched": "where you looked, when nothing was found"}],
   "notes": ["Things the user should know before approving", ...]}

Artifact pages cannot load pictures from other sites, so every picture is
copied next to the page and published with it.
"""

import argparse
import html
import json
import shutil
from pathlib import Path

from PIL import Image

SKILL = Path(__file__).resolve().parent.parent
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
         '<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:'
         'wght@400;500;600&family=IBM+Plex+Sans+Condensed:wght@600&display=swap" rel="stylesheet">')
esc = html.escape


def page(title: str, search: str, body: str, script: str = "") -> str:
    css = (SKILL / "assets" / "review.css").read_text(encoding="utf-8")
    return (f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{esc(title)}</title>\n'
            f'<meta name="claude:search" content="{esc(search)}">\n{FONTS}\n<style>\n{css}</style>\n</head>\n<body>\n'
            f'<main>\n{body}\n</main>\n{script}\n</body>\n</html>\n')


def tiles(items) -> str:
    cells = "".join(f'<div class="tile{" hot" if hot else ""}"><b>{n}</b><span>{esc(label)}</span></div>'
                    for n, label, hot in items)
    return f'<section class="tiles" aria-label="Summary">{cells}</section>'


def file_list(out: Path) -> str:
    files = [{"as": str(p.relative_to(out)), "path": str(p.resolve())}
             for p in sorted(out.rglob("*")) if p.is_file() and not p.name.startswith("sheet-")]
    files.sort(key=lambda f: f["as"] != "index.html")
    return json.dumps(files)


def cmd_catalog(args) -> int:
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    out = Path(args.out)
    year, coins = plan["year"], plan["coins"]
    new = [c for c in coins if c["status"] == "new"]
    keep = [c for c in coins if c["status"] == "keep"]
    fix = [c for c in coins if c["status"] == "fix"]
    own = [c for c in coins if c["own"]]

    rows = []
    for c in coins:
        has_pic = (out / "img" / f"{c['id']}.jpg").exists()
        photo = (f'<img class="coin" src="img/{c["id"]}.jpg" alt="{esc(c["country"])}: {esc(c["feature"])}" '
                 f'width="72" height="72" loading="lazy">' if has_pic
                 else '<span class="coin none" role="img" aria-label="No picture yet">?</span>')
        chip = {"new": ("new", "Add"), "keep": ("keep", "In catalog"), "fix": ("warn", "Fix")}[c["status"]]
        pic = ('<span class="chip warn">Ours, placeholder</span>' if c["own"]
               else f'<a href="{esc(c["image"])}">ECB picture</a>')
        vol = f'{int(c["volume"]):,}' if str(c["volume"]).isdigit() else "–"
        rows.append(f'<tr data-s="{c["status"]}"><td class="ph">{photo}</td>'
                    f'<td><span class="chip {chip[0]}">{chip[1]}</span></td><td class="country">{esc(c["country"])}</td>'
                    f'<td>{esc(c["feature"])}</td><td class="num">{vol}</td><td class="id">{c["id"]}</td><td>{pic}</td></tr>')

    notes = ""
    if plan.get("notes"):
        items = "".join(f'<p><strong>{esc(n["title"])}.</strong> {esc(n["body"])}</p>' for n in plan["notes"])
        notes = f'<section class="note"><h2>Needs a decision before approving</h2>{items}</section>'

    body = f'''<header>
<h1>Catalog update review: {year} commemorative coins</h1>
<p class="lede">What the European Central Bank lists for {year}, compared with <code>data/catalog.csv</code>. Nothing has been written yet. Checked on {esc(plan["checked"])}.</p>
</header>
{tiles([(len(coins), "coins on the ECB page", False), (len(keep) + len(fix), "already in the catalog", False),
        (len(new), "missing, to be added", True), (len(fix), "existing coins to fix", bool(fix)),
        (len(own), "need our own picture", False), (0, "existing IDs changed", False)])}
{notes}
<section><div class="bar">
<div class="seg" role="group" aria-label="Filter coins">
<button type="button" id="f-change" aria-pressed="true">To add or fix ({len(new) + len(fix)})</button>
<button type="button" id="f-keep" aria-pressed="false">Unchanged ({len(keep)})</button>
<button type="button" id="f-all" aria-pressed="false">All ({len(coins)})</button>
</div><span class="count" id="count"></span></div></section>
<div class="wrap"><table>
<thead><tr><th>Photo</th><th>Status</th><th>Country</th><th>Feature</th><th class="num">Volume</th><th>Coin ID</th><th>Picture</th></tr></thead>
<tbody id="rows">{"".join(rows)}</tbody></table></div>
<section class="rules"><h2>How the IDs and pictures were assigned</h2><ul>
<li>Coins already in the catalog were matched by country and feature. Their IDs are untouched.</li>
<li>New coins take the next free number for their country, oldest issue first.</li>
<li>A coin with a real ECB picture keeps the ECB address. Each picture was opened and checked against the coin it is listed for.</li>
<li>A coin without one gets <code>https://myeurocoins.org/images/coins/&lt;coin ID&gt;.jpg</code>, which serves a placeholder until a real picture replaces the file.</li>
</ul></section>
<footer>Source: <a href="{esc(plan["source"])}">ecb.europa.eu, €2 commemorative coins {year}</a>. Rows are in order of issue, oldest first.</footer>'''
    script = '''<script>
function show(f){let n=0;for(const r of document.querySelectorAll("#rows tr")){const s=r.dataset.s;const on=f==="all"||(f==="keep"?s==="keep":s!=="keep");r.hidden=!on;if(on)n++;}
document.getElementById("count").textContent=n+" coins shown";for(const k of ["change","keep","all"])document.getElementById("f-"+k).setAttribute("aria-pressed",String(k===f));}
for(const k of ["change","keep","all"])document.getElementById("f-"+k).addEventListener("click",()=>show(k));show("change");
</script>'''
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page(
        f"Catalog update review {year}",
        f"Review sheet for a euro coin catalog update. It compares the commemorative 2 euro coins the European Central "
        f"Bank lists for {year} with those already in the catalog, and shows each missing coin with its photo and the "
        f"ID, volume and picture source it would get. A table with status chips and a filter.",
        body, script), encoding="utf-8")
    print(f"TITLE: Catalog update review {year}\nFILES: {file_list(out)}")
    return 0


def cmd_photos(args) -> int:
    data = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
    out = Path(args.out)
    (out / "img").mkdir(parents=True, exist_ok=True)
    year, coins = data["year"], data["coins"]
    with Image.open(SKILL / "assets" / "placeholder.jpg") as im:
        im.resize((300, 300)).save(out / "img" / "placeholder.jpg", quality=88)

    cards, found = [], 0
    for c in coins:
        if c.get("picture"):
            found += 1
            with Image.open(c["picture"]) as im:
                im.convert("RGB").resize((300, 300), Image.LANCZOS).save(out / "img" / f"{c['id']}.jpg", quality=88)
            right = (f'<figure class="found"><img src="img/{c["id"]}.jpg" alt="{esc(c["country"])}: {esc(c["feature"])}" '
                     f'width="200" height="200"><figcaption>Found</figcaption></figure>')
            oj = (f'<a href="{esc(c["oj_url"])}">{esc(c.get("oj_ref") or "Official Journal")}</a>' if c.get("oj_url")
                  else "No link found")
            details = (f'<dt>Check</dt><dd><span class="chip ok">Matches</span> {esc(c.get("check", ""))}</dd>'
                       f'<dt>Source</dt><dd><a href="{esc(c["source_url"])}">{esc(c.get("source_name") or c["source_url"])}</a></dd>'
                       f'<dt>Official Journal</dt><dd>{oj}</dd>')
        else:
            right = '<figure class="found"><span class="coin none" role="img" aria-label="Nothing found">?</span><figcaption>Nothing found</figcaption></figure>'
            details = (f'<dt>Result</dt><dd><span class="chip warn">Keeps the placeholder</span></dd>'
                       f'<dt>Searched</dt><dd>{esc(c.get("searched", ""))}</dd>')
        cards.append(f'''<article class="card"><div class="pics">
<figure class="now"><img src="img/placeholder.jpg" alt="Placeholder coin" width="96" height="96"><figcaption>Now</figcaption></figure>
<span class="arrow" aria-hidden="true">→</span>{right}</div>
<div class="meta"><span class="country-label">{esc(c["country"])}</span><h2>{esc(c["feature"])}</h2>
<span class="idline">{c["id"]}</span><dl>{details}</dl></div></article>''')

    notes = ""
    if data.get("notes"):
        notes = ('<section class="note"><h3>Things to know before approving</h3><ul>'
                 + "".join(f"<li>{esc(n)}</li>" for n in data["notes"]) + "</ul></section>")
    body = f'''<header><h1>Missing coin photos: {year} commemoratives</h1>
<p class="lede">Coins from {year} that have no correct picture on the ECB site, and the picture found for each. Nothing has been replaced yet.</p></header>
{tiles([(len(coins), "coins on a placeholder", False), (found, "pictures found", True),
        (len(coins) - found, "still without a picture", False)])}
<section class="cards">{"".join(cards)}</section>
{notes}
<section class="rules"><h3>What approval does</h3><ul>
<li>Each approved picture is saved over the placeholder file of the same name in the site repo, under <code>images/coins/</code>.</li>
<li>Its source is recorded in <code>images/coins/SOURCES.md</code>.</li>
<li>The catalog and the coin IDs do not change.</li></ul></section>'''
    (out / "index.html").write_text(page(
        f"Missing coin photos {year}",
        f"Review sheet for pictures found for {year} commemorative 2 euro coins that the European Central Bank shows "
        f"without a correct picture. Each card shows the current placeholder next to the picture found, with the coin "
        f"ID, the source page and the check made. Part of a euro coin catalog update.",
        body), encoding="utf-8")
    print(f"TITLE: Missing coin photos {year}\nFILES: {file_list(out)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("catalog"); p.add_argument("--plan", required=True); p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_catalog)
    p = sub.add_parser("photos"); p.add_argument("--candidates", required=True); p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_photos)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
