#!/usr/bin/env python3
"""
Regenerate catalog.js from data/catalog.csv, prove no coin ID was lost, and
put the result in both repos. Commits nothing.

  python3 publish_to_site.py            # run from the coins2025 repo root
  python3 publish_to_site.py --dry-run  # compare only

Steps: tools/generate_catalog_js.py -> compare with the site's committed
js/catalog.js -> copy to data/catalog.js and <site>/js/catalog.js -> bump the
?v=<date> on the catalog <script> in <site>/index.html (browsers cache
catalog.js for 4 hours; without a new address visitors keep the old catalog).

The site's copy also gets one extra line, `const euroCatalogInfo={...};`, which
the page footer shows as "Catalog updated <date> · <n> coins added". It holds
the date of this release (`updated`) and the size and date of the last release
that added coins (`added`, `addedOn`). Additions on the same day add up; a
release that only fixes pictures or descriptions moves `updated` and keeps the
last addition. data/catalog.js stays the plain catalog.
"""

import argparse
import datetime
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


def load(text: str) -> dict:
    m = re.search(r"\[.*\]", text, re.S)
    return {c["id"]: c for c in json.loads(m.group(0))}


INFO_RE = re.compile(r"const euroCatalogInfo=(\{[^\[\]{}]*\});")


def next_info(old_text: str, added: int, today: str) -> dict:
    m = INFO_RE.search(old_text)
    info = json.loads(m.group(1)) if m else {}
    if added:
        same_day = info.get("addedOn") == today
        info["added"] = (info.get("added", 0) if same_day else 0) + added
        info["addedOn"] = today
    info["updated"] = today
    return info


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="../myeurocoins-site")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--feature-fixed", nargs="*", default=[], metavar="COIN_ID",
                    help="Coin IDs whose description was corrected on purpose with catalog_apply --allow-feature-fix.")
    args = ap.parse_args()
    site = Path(args.site)

    subprocess.run([sys.executable, "tools/generate_catalog_js.py"], check=True)
    new_text = Path("tmp/catalog.js").read_text(encoding="utf-8")
    new = load(new_text)
    old_text = subprocess.run(["git", "-C", str(site), "show", "HEAD:js/catalog.js"],
                              capture_output=True, text=True, check=True).stdout
    old = load(old_text)

    missing = sorted(set(old) - set(new))
    added = sorted(set(new) - set(old))
    changed = [k for k in old if k in new and old[k] != new[k]]
    frozen_changed = [k for k in changed
                      if any(old[k][f] != new[k][f] for f in ("type", "year", "country", "series", "value"))
                      or (old[k]["feature"] != new[k]["feature"] and k not in args.feature_fixed)]
    empty_image = [k for k, c in new.items() if not str(c["image"]).strip()]

    print(f"site catalog: {len(old)} coins -> new catalog: {len(new)} coins")
    print(f"added: {len(added)}")
    print(f"existing coins changed (picture/volume/approved description): {changed or 'none'}")
    if missing or frozen_changed or empty_image:
        print(f"ABORT: IDs missing: {missing} | frozen fields changed: {frozen_changed} | empty image: {empty_image}",
              file=sys.stderr)
        return 1
    if args.dry_run:
        print("Dry run: nothing copied.")
        return 0
    if not added and not changed:
        print("Catalog is identical to the site's; nothing to publish.")
        return 0

    shutil.copyfile("tmp/catalog.js", "data/catalog.js")
    info = next_info(old_text, len(added), datetime.date.today().isoformat())
    (site / "js" / "catalog.js").write_text(
        new_text.rstrip("\n") + "\nconst euroCatalogInfo=" + json.dumps(info, separators=(",", ":")) + ";\n",
        encoding="utf-8")
    print(f"footer line: {info}")

    index = site / "index.html"
    html = index.read_text(encoding="utf-8")
    version = datetime.date.today().isoformat()
    pattern = re.compile(r'(<script src="js/catalog\.js)(\?v=[^"]*)?(")')
    if len(pattern.findall(html)) != 1:
        print("ABORT: expected exactly one catalog <script> tag in index.html", file=sys.stderr)
        return 1
    current = (pattern.search(html).group(2) or "")[3:]
    if current.startswith(version):  # another release on the same day needs a new address
        version = f"{version}.{int(current.split('.')[1]) + 1 if '.' in current else 2}"
    index.write_text(pattern.sub(rf"\1?v={version}\3", html), encoding="utf-8")

    print(f"copied catalog.js to data/ and {site / 'js'}; index.html now loads js/catalog.js?v={version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
