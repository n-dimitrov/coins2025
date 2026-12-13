#!/usr/bin/env python3
"""
Apply an approved set of changes to data/catalog.csv, safely.

Changes file (JSON):
{
  "add":    [{"type","year","country","series","value","id","image","feature","volume"}, ...],
  "update": [{"id": "...", "image": "...", "volume": "..."}, ...]   # image and/or volume only
}

Safety rules (the run aborts, writing nothing, if any is broken):
- An existing coin ID is never changed or removed.
- Only `image` and `volume` of an existing row may be updated
  (plus `feature`, only with --allow-feature-fix).
- No duplicate IDs, no "XXX" country codes, no empty image, integer-or-empty volume.

Use --dry-run to see what would happen without writing.
"""

import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path

FIELDS = ["type", "year", "country", "series", "value", "id", "image", "feature", "volume"]
FROZEN = ["type", "year", "country", "series", "value", "id", "feature"]
ID_RE = re.compile(r"^(CC|RE)\d{4}[A-Z]{3}-[A-Z]-[A-Z0-9]+-\d{3}$")


def dump(rows) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def fail(msg: str) -> None:
    print(f"ABORT: {msg}", file=sys.stderr)
    raise SystemExit(1)


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply approved changes to the coin catalog CSV.")
    parser.add_argument("--changes", required=True, help="JSON file with 'add' and 'update' lists.")
    parser.add_argument("--csv", default="data/catalog.csv", help="Catalog CSV path.")
    parser.add_argument("--dry-run", action="store_true", help="Check and report, write nothing.")
    parser.add_argument("--allow-feature-fix", action="store_true",
                        help="Also allow 'feature' in updates, to correct a wrong or empty description. "
                             "Never changes an ID. Use only for corrections the user approved.")
    args = parser.parse_args()

    csv_path = Path(args.csv)
    original_text = csv_path.read_bytes().decode("utf-8")
    rows = list(csv.DictReader(io.StringIO(original_text, newline="")))
    if dump(rows) != original_text:
        fail("catalog does not round-trip byte-for-byte; refusing to rewrite it.")

    before = {r["id"]: dict(r) for r in rows}
    if len(before) != len(rows):
        fail("catalog already contains duplicate IDs.")

    changes = json.loads(Path(args.changes).read_text(encoding="utf-8"))
    adds = changes.get("add", [])
    updates = changes.get("update", [])

    # --- updates: image / volume only, on existing IDs ---
    by_id = {r["id"]: r for r in rows}
    feature_fixed = set()
    for upd in updates:
        cid = upd.get("id")
        if cid not in by_id:
            fail(f"update targets unknown ID {cid}")
        editable = {"id", "image", "volume"} | ({"feature"} if args.allow_feature_fix else set())
        extra = set(upd) - editable
        if extra:
            fail(f"update of {cid} touches frozen fields: {sorted(extra)}")
        if "feature" in upd:
            if not str(upd["feature"]).strip():
                fail(f"refusing to blank the feature of {cid}")
            feature_fixed.add(cid)
        for key in ("image", "volume", "feature"):
            if key in upd:
                by_id[cid][key] = str(upd[key])

    # --- adds: new IDs only ---
    seen = set(by_id)
    new_rows = []
    for add in adds:
        missing = [f for f in FIELDS if f not in add]
        if missing:
            fail(f"new coin {add.get('id')} is missing fields: {missing}")
        row = {f: str(add[f]) for f in FIELDS}
        row["value"] = str(float(row["value"]))
        if row["id"] in seen:
            fail(f"new coin reuses an existing ID: {row['id']}")
        seen.add(row["id"])
        new_rows.append(row)

    # insert each new row at the end of its (type, year) block, then keep the block sorted by country
    for row in new_rows:
        key = (row["type"], row["year"])
        idx = [i for i, r in enumerate(rows) if (r["type"], r["year"]) == key]
        if idx:
            pos = idx[-1] + 1
        else:
            earlier = [i for i, r in enumerate(rows) if r["type"] == row["type"] and r["year"] <= row["year"]]
            pos = (earlier[-1] + 1) if earlier else len(rows)
        rows.insert(pos, row)
    for key in {(r["type"], r["year"]) for r in new_rows}:
        idx = [i for i, r in enumerate(rows) if (r["type"], r["year"]) == key]
        block = sorted((rows[i] for i in idx), key=lambda r: r["country"])
        for i, r in zip(idx, block):
            rows[i] = r

    # --- final checks on the whole catalog ---
    after = {}
    for r in rows:
        if r["id"] in after:
            fail(f"duplicate ID after merge: {r['id']}")
        after[r["id"]] = r
        if not ID_RE.match(r["id"]) or "XXX" in r["id"]:
            fail(f"malformed ID: {r['id']}")
        if not r["image"].strip():
            fail(f"empty image for {r['id']}")
        if r["volume"] and not r["volume"].isdigit():
            fail(f"non-integer volume for {r['id']}: {r['volume']!r}")
        if r["id"][2:6] != r["year"] or r["id"][:2] != r["type"]:
            fail(f"ID does not match type/year: {r['id']}")
    for cid, old in before.items():
        if cid not in after:
            fail(f"existing ID disappeared: {cid}")
        for f in FROZEN:
            if f == "feature" and cid in feature_fixed:
                continue
            if after[cid][f] != old[f]:
                fail(f"frozen field {f} changed on {cid}")

    changed = [cid for cid, old in before.items() if after[cid] != old]
    print(f"Existing coins: {len(before)} (all IDs preserved)")
    print(f"Updated (image/volume{'/feature' if feature_fixed else ''} only): {len(changed)}")
    for cid in changed:
        note = f"  feature: {before[cid]['feature']!r} -> {after[cid]['feature']!r}" if cid in feature_fixed else ""
        print(f"  ~ {cid}{note}")
    print(f"Added: {len(new_rows)}")
    for r in new_rows:
        print(f"  + {r['id']}  {r['country']}: {r['feature']}")
    print(f"Total after: {len(rows)}")

    if args.dry_run:
        print("Dry run: nothing written.")
        return 0
    csv_path.write_bytes(dump(rows).encode("utf-8"))
    print(f"Wrote {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
