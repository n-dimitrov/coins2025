#!/usr/bin/env python3
"""
Manage the pictures we host ourselves in the site repo (images/coins/).

Create placeholders for every coin in a plan that is on our own address:
  python3 prepare_image.py placeholders --plan tmp/updates/cc_2026.json

Turn a found picture into a coin picture (crop to the coin, 540x540 JPG):
  python3 prepare_image.py crop --src found.png --out <scratch>/final/<coin ID>.jpg

Install an approved picture over the placeholder:
  python3 prepare_image.py install --src <scratch>/final/<coin ID>.jpg --id <coin ID>

The file name is always <coin ID>.jpg because the catalog already points at
https://myeurocoins.org/images/coins/<coin ID>.jpg and never changes.
After 'placeholders' or 'install', update images/coins/SOURCES.md by hand.
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageChops

OWN_BASE = "https://myeurocoins.org/images/coins/"


def coins_dir(site: str) -> Path:
    d = Path(site) / "images" / "coins"
    if not (d / "placeholder.jpg").exists():
        sys.exit(f"ABORT: {d / 'placeholder.jpg'} not found; is --site the myeurocoins-site repo?")
    return d


def cmd_placeholders(args) -> int:
    d = coins_dir(args.site)
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    ids = [c["id"] for c in plan["coins"] if c["own"]]
    ids += [u["id"] for u in plan.get("update", []) if u.get("image", "").startswith(OWN_BASE) and u["id"] not in ids]
    for cid in ids:
        target = d / f"{cid}.jpg"
        if target.exists():
            print(f"exists, left alone: {target.name}")
        else:
            shutil.copyfile(d / "placeholder.jpg", target)
            print(f"placeholder created: {target.name}")
    print(f"{len(ids)} coins on our own address. Add new ones to {d / 'SOURCES.md'}.")
    return 0


def cmd_crop(args) -> int:
    im = Image.open(args.src).convert("RGB")
    white = Image.new("RGB", im.size, "white")
    box = ImageChops.difference(im, white).convert("L").point(lambda p: 255 if p > 18 else 0).getbbox()
    if not box:
        sys.exit("ABORT: picture is blank")
    left, top, right, bottom = box
    side = int(max(right - left, bottom - top) * 1.06)
    cx, cy = (left + right) // 2, (top + bottom) // 2
    square = Image.new("RGB", (side, side), "white")
    square.paste(im, (side // 2 - cx, side // 2 - cy))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    square.resize((540, 540), Image.LANCZOS).save(out, "JPEG", quality=90)
    print(f"{args.src} {im.size} -> {out} 540x540 (coin box {box}). Read it to check the crop.")
    return 0


def cmd_install(args) -> int:
    d = coins_dir(args.site)
    with Image.open(args.src) as im:
        if im.format != "JPEG" or im.size != (540, 540):
            sys.exit("ABORT: install expects a 540x540 JPEG; run 'crop' first.")
    target = d / f"{args.id}.jpg"
    if not target.exists():
        sys.exit(f"ABORT: {target} does not exist; the catalog would not point at it. Check the coin ID.")
    shutil.copyfile(args.src, target)
    print(f"installed {target}. Record the source in {d / 'SOURCES.md'}.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("placeholders"); p.add_argument("--plan", required=True)
    p.add_argument("--site", default="../myeurocoins-site"); p.set_defaults(fn=cmd_placeholders)
    p = sub.add_parser("crop"); p.add_argument("--src", required=True); p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_crop)
    p = sub.add_parser("install"); p.add_argument("--src", required=True); p.add_argument("--id", required=True)
    p.add_argument("--site", default="../myeurocoins-site"); p.set_defaults(fn=cmd_install)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
