#!/usr/bin/env python3
"""
Download the ECB picture of every coin in a plan and build contact sheets, so
each picture can be checked by eye against the coin it is listed for.

  python3 fetch_images.py --plan tmp/updates/cc_2026.json --out <scratch>/review-2026

Writes <out>/img/<coin ID>.jpg (220 px thumbnails, used by the review page) and
<out>/sheet-N.jpg (labelled grids of 16; Read these and compare each picture
with the plan's feature text). Coins on our own picture address are skipped.
"""

import argparse
import io
import json
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw


def download(url: str) -> bytes:
    for attempt in range(4):
        r = subprocess.run(["curl", "-sS", "-f", "-L", "-A", "Mozilla/5.0", url], capture_output=True)
        if r.returncode == 0 and r.stdout:
            return r.stdout
        time.sleep(8 * (attempt + 1))  # sites answer 429 when asked too fast
    raise RuntimeError(f"could not download {url}: {r.stderr.decode(errors='replace').strip()}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", required=True, help="Folder outside the repos, e.g. in the session scratchpad.")
    args = ap.parse_args()

    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    out = Path(args.out)
    (out / "img").mkdir(parents=True, exist_ok=True)

    done, failed = [], []
    for coin in plan["coins"]:
        if coin["own"]:
            continue
        try:
            im = Image.open(io.BytesIO(download(coin["image"]))).convert("RGB")
            im.thumbnail((220, 220))
            im.save(out / "img" / f"{coin['id']}.jpg", quality=88)
            done.append(coin)
        except Exception as exc:  # noqa: BLE001
            failed.append((coin["id"], str(exc)))

    for n in range(0, len(done), 16):
        chunk = done[n:n + 16]
        sheet = Image.new("RGB", (4 * 230, ((len(chunk) + 3) // 4) * 262), "white")
        draw = ImageDraw.Draw(sheet)
        for i, coin in enumerate(chunk):
            x, y = (i % 4) * 230, (i // 4) * 262
            sheet.paste(Image.open(out / "img" / f"{coin['id']}.jpg"), (x + 5, y + 36))
            draw.text((x + 5, y + 4), coin["id"], fill="black")
            draw.text((x + 5, y + 18), f"{coin['country']}: {coin['feature']}"[:38], fill=(90, 90, 90))
        path = out / f"sheet-{n // 16 + 1}.jpg"
        sheet.save(path, quality=85)
        print(f"contact sheet: {path}")

    print(f"downloaded {len(done)} pictures to {out / 'img'}")
    for cid, err in failed:
        print(f"FAILED {cid}: {err}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
