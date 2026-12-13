#!/usr/bin/env python3
"""
Compare one ECB commemorative year page with data/catalog.csv and write a
change plan. Writes nothing to the catalog.

Input  (--scraped): JSON list of the coins on the ECB page, IN PAGE ORDER
                    (the ECB lists newest first):
    [{"country": "Monaco", "feature": "...", "volume": "15 000",
      "image": "comm_2026/Monaco_resize540p.jpg"}, ...]

Output (--out, default tmp/updates/cc_<year>.json): the plan, which is also the
input of tools/catalog_apply.py:
    {"year", "source", "checked",
     "coins":  every coin on the page in issue order, with status new|keep|fix,
     "add":    rows to append,
     "update": image/volume changes on existing rows,
     "notes":  problems a person must look at before approving}

Rules it applies:
- A coin already in the catalog is matched by country + feature and keeps its ID.
- A new coin gets the next free CC number for its country and year, oldest
  issue first (bottom of the ECB page first).
- No real ECB picture (placeholder) -> our own address named by coin ID.
- data/catalog_exceptions.json lists coins whose picture deliberately differs
  from the ECB page (the ECB sometimes shows the wrong file); they are not
  reported again.
"""

import argparse
import csv
import datetime
import json
import re
import sys
import urllib.parse
from pathlib import Path

ECB_PAGE = "https://www.ecb.europa.eu/euro/coins/comm/html/comm_{year}.en.html"
OWN_BASE = "https://myeurocoins.org/images/coins/"

CODES = {
    "Andorra": "AND", "Austria": "AUT", "Belgium": "BEL", "Bulgaria": "BGR",
    "Croatia": "HRV", "Cyprus": "CYP", "Estonia": "EST", "Finland": "FIN",
    "France": "FRA", "Germany": "DEU", "Greece": "GRC", "Ireland": "IRL",
    "Italy": "ITA", "Latvia": "LVA", "Lithuania": "LTU", "Luxembourg": "LUX",
    "Malta": "MLT", "Monaco": "MCO", "Netherlands": "NLD", "Portugal": "PRT",
    "San Marino": "SMR", "Slovakia": "SVK", "Slovenia": "SVN", "Spain": "ESP",
    "Vatican City": "VAT",
}
COUNTRY_ALIASES = {"Vatican": "Vatican City", "Vatican City State": "Vatican City", "The Netherlands": "Netherlands"}


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def parse_volume(text) -> str:
    """'1 000 000 coins' / '2.49 million' / '100,000' -> integer string, or ''."""
    if text is None:
        return ""
    cleaned = str(text).lower().replace("coins", "").replace("coin", "").strip()
    if not cleaned:
        return ""
    m = re.search(r"([\d.,]+)\s*million", cleaned)
    if m:
        return str(int(round(float(m.group(1).replace(",", ".")) * 1_000_000)))
    digits = re.sub(r"[\s,. ]", "", cleaned)
    return digits if digits.isdigit() else ""


def image_url(page_url: str, src: str) -> str:
    full = urllib.parse.urljoin(page_url, src)
    parts = urllib.parse.urlsplit(full)
    path = urllib.parse.quote(urllib.parse.unquote(parts.path))
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def main() -> int:
    ap = argparse.ArgumentParser(description="Plan a commemorative-coin catalog update for one year.")
    ap.add_argument("--year", required=True)
    ap.add_argument("--scraped", required=True, help="JSON list of coins from the ECB page, in page order.")
    ap.add_argument("--csv", default="data/catalog.csv")
    ap.add_argument("--out", help="Plan file (default tmp/updates/cc_<year>.json).")
    ap.add_argument("--exceptions", default="data/catalog_exceptions.json",
                    help="JSON {coin ID: reason} of pictures deliberately different from the ECB page.")
    args = ap.parse_args()

    year = str(args.year)
    page_url = ECB_PAGE.format(year=year)
    scraped = json.loads(Path(args.scraped).read_text(encoding="utf-8"))
    with open(args.csv, newline="", encoding="utf-8") as fh:
        catalog = list(csv.DictReader(fh))
    existing = [r for r in catalog if r["type"] == "CC" and r["year"] == year]
    exc_path = Path(args.exceptions)
    exceptions = json.loads(exc_path.read_text(encoding="utf-8")) if exc_path.exists() else {}
    all_ids = {r["id"] for r in catalog}

    notes = []
    coins = []
    matched_ids = set()

    # oldest issue first: the ECB page lists newest first
    for item in reversed(scraped):
        country = COUNTRY_ALIASES.get(item["country"].strip(), item["country"].strip())
        feature = " ".join(item.get("feature", "").split())
        src = item.get("image", "")
        if country not in CODES:
            notes.append({
                "title": f"Not handled automatically: {country}",
                "body": f"'{feature}' is listed under '{country}', which is not a single issuing country. "
                        "Joint euro-area issues have one row per country and a three-letter series code "
                        "(see SKILL.md, Joint issues). Add these rows by hand.",
            })
            continue
        placeholder = (not src) or ("placeholder" in src.lower())
        coins.append({
            "country": country, "code": CODES[country], "feature": feature,
            "volume": parse_volume(item.get("volume")),
            "ecb_image": "" if placeholder else image_url(page_url, src),
        })

    # match against the catalog
    for coin in coins:
        hit = [r for r in existing
               if r["country"] == coin["country"] and norm(r["feature"]) == norm(coin["feature"])
               and r["id"] not in matched_ids]
        if hit:
            coin["row"] = hit[0]
            matched_ids.add(hit[0]["id"])

    unmatched_existing = [r for r in existing if r["id"] not in matched_ids]
    for r in unmatched_existing:
        same_country = [c["feature"] for c in coins if c["country"] == r["country"] and "row" not in c]
        notes.append({
            "title": f"Catalog coin not found on the ECB page: {r['id']}",
            "body": f"{r['country']}: '{r['feature']}'. "
                    + (f"Unmatched ECB coins for that country: {same_country}. If one is the same coin with "
                       "reworded text, it must keep this ID: remove it from 'add' and 'coins' by hand."
                       if same_country else "The ECB no longer lists it. It stays in the catalog."),
        })

    # the same ECB file used for two coins means one of them shows the wrong picture
    by_file = {}
    for coin in coins:
        if coin["ecb_image"]:
            by_file.setdefault(coin["ecb_image"], []).append(coin)
    for url, group in by_file.items():
        # a coin whose catalog row already points elsewhere has been dealt with
        group = [c for c in group if not ("row" in c and urllib.parse.unquote(c["row"]["image"]) != urllib.parse.unquote(url))]
        if len(group) > 1:
            names = "; ".join(f"{c['country']}: {c['feature']}" for c in group)
            notes.append({
                "title": "One ECB picture is used for several coins",
                "body": f"{url} is listed for: {names}. Open it, see which coin it shows, and give the "
                        "other one our own address (set its image by hand and mark it status 'fix' or own).",
            })

    # assign IDs
    used = {}
    for r in existing:
        m = re.match(rf"CC{year}([A-Z]{{3}})-A-CC(\d+)-200$", r["id"])
        if m:
            used.setdefault(m.group(1), set()).add(int(m.group(2)))

    add, update, review = [], [], []
    for coin in coins:
        row = coin.get("row")
        if row:
            entry = {"status": "keep", "id": row["id"], "image": row["image"]}
            change = {}
            if not row["volume"] and coin["volume"]:
                change["volume"] = coin["volume"]
            if coin["ecb_image"] and urllib.parse.unquote(row["image"]) != urllib.parse.unquote(coin["ecb_image"]) \
                    and not row["image"].startswith(OWN_BASE) and row["id"] not in exceptions:
                notes.append({
                    "title": f"Picture address differs for {row['id']}",
                    "body": f"Catalog: {row['image']} / ECB now: {coin['ecb_image']}. Look at both before deciding; "
                            "nothing is changed automatically.",
                })
            if row["volume"] and coin["volume"] and row["volume"] != coin["volume"]:
                notes.append({
                    "title": f"Volume differs for {row['id']}",
                    "body": f"Catalog: {row['volume']} / ECB now: {coin['volume']}. Not changed automatically.",
                })
            if change:
                update.append({"id": row["id"], **change})
                entry["status"] = "fix"
            volume = change.get("volume", row["volume"])
        else:
            nums = used.setdefault(coin["code"], set())
            n = 1
            while n in nums:
                n += 1
            nums.add(n)
            cid = f"CC{year}{coin['code']}-A-CC{n}-200"
            if cid in all_ids:
                print(f"ABORT: generated ID already exists: {cid}", file=sys.stderr)
                return 1
            image = coin["ecb_image"] or f"{OWN_BASE}{cid}.jpg"
            add.append({
                "type": "CC", "year": year, "country": coin["country"], "series": f"CC-{year}",
                "value": 2.0, "id": cid, "image": image, "feature": coin["feature"], "volume": coin["volume"],
            })
            entry = {"status": "new", "id": cid, "image": image}
            volume = coin["volume"]
        review.append({
            **entry, "country": coin["country"], "feature": coin["feature"], "volume": volume,
            "own": entry["image"].startswith(OWN_BASE),
        })

    plan = {
        "year": year, "source": page_url, "checked": datetime.date.today().isoformat(),
        "coins": review, "add": add, "update": update, "notes": notes,
    }
    out = Path(args.out or f"tmp/updates/cc_{year}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")

    own = [c for c in review if c["own"] and c["status"] == "new"]
    print(f"ECB page: {len(scraped)} entries | already in catalog: {len(matched_ids)} | to add: {len(add)} "
          f"| volume fills: {len(update)} | new coins on our own picture address: {len(own)}")
    for n in notes:
        print(f"NOTE: {n['title']}\n      {n['body']}")
    print(f"Plan written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
