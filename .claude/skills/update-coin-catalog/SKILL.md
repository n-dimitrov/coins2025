---
name: update-coin-catalog
description: Update the My EuroCoins coin catalog (data/catalog.csv → catalog.js → myeurocoins.org) with new euro coins from the European Central Bank. Use this whenever the user wants to update, refresh or check the coin catalog, add missing or new coins or a new year of €2 commemoratives, see what the ECB has published since the last update, fix a wrong coin picture, find or replace a missing coin photo or placeholder, or release a catalog change to the site — even if they only say "update the catalog", "add 2026", "any new coins?" or "the photo for X is wrong".
---

# Update the coin catalog

The catalog of euro coins lives in this repo as `data/catalog.csv`. It is turned
into `catalog.js` and copied to the live site's repo, `../myeurocoins-site`,
which serves https://myeurocoins.org. This skill adds the coins the ECB has
published since the last update, one year at a time, with the user approving
each step from a review page.

## Three rules that outrank everything else

1. **An existing coin ID never changes or disappears.** Users' collections are
   stored by coin ID (Firestore `users/{uid}/coins/{coinId}`). A changed ID
   silently moves someone's coin to a different one. Only `image` and `volume`
   of an existing row may ever be edited. `tools/catalog_apply.py` enforces
   this; do not edit `data/catalog.csv` by hand or with any other tool.
2. **Do only what the user named, then stop.** One year per approval. Finishing
   2025 is not permission to start 2026; "approved" for the catalog rows is not
   permission to commit, and "commit" is not permission to merge to `main`
   (that is the production release). Report, then wait.
3. **The user approves from a published review page with photos**, not from a
   table in chat. Nothing is written to the catalog or the site repo before
   the matching approval.

## Where things are

| Thing | Location |
|---|---|
| Source of truth | `data/catalog.csv` (CRLF, columns `type,year,country,series,value,id,image,feature,volume`) |
| Safe writer | `tools/catalog_apply.py --changes <plan.json> [--dry-run]` |
| Plans and scrape files | `tmp/updates/` (git-ignored) |
| Known picture exceptions | `data/catalog_exceptions.json` |
| Site repo | `../myeurocoins-site` (branch `develop`; `main` is production) |
| Pictures we host | `../myeurocoins-site/images/coins/<coin ID>.jpg` + `SOURCES.md` |
| Scripts for this skill | `.claude/skills/update-coin-catalog/scripts/` |

Run every command from the `coins2025` repo root. Keep downloads and review
pages in the session scratchpad, not in either repo. In zsh never name a shell
variable `path` (it replaces `PATH`).

`../myeurocoins-site/tools/` is a stale copy of the catalog with text volumes;
never generate from it.

## The workflow for one year

Ask which year if the user did not say. Then go through the steps in order.
Steps marked **GATE** end with a question to the user; stop there.

### 1. Read the ECB page

Open `https://www.ecb.europa.eu/euro/coins/comm/html/comm_<year>.en.html` with
the Chrome tools and extract every coin with the snippet in
`references/ecb-extract.md`. Save the result, in page order, as
`tmp/updates/ecb_<year>.json`.

The Chrome route is deliberate: it needs no Selenium setup and lets you see the
page. The old `tools/scrape_cc_catalog.py` numbers coins by page position and
skips coins without pictures, which is exactly what shifts IDs; do not use it.

### 2. Plan

```bash
python3 .claude/skills/update-coin-catalog/scripts/plan_update.py --year <year> --scraped tmp/updates/ecb_<year>.json
```

This writes `tmp/updates/cc_<year>.json` and writes nothing else. It matches
coins already in the catalog by country and feature (they keep their IDs),
gives each new coin the next free number for its country counting from the
oldest issue, and puts coins without an ECB picture on our own address,
`https://myeurocoins.org/images/coins/<coin ID>.jpg`.

Read every `NOTE` it prints. Each one is a case the script will not decide:

- *Catalog coin not found on the ECB page* — usually the ECB reworded the
  feature. If an unmatched ECB coin is the same coin, it must keep the existing
  ID: edit the plan so it is `keep`, not `new` (remove it from `add`).
- *One ECB picture is used for several coins* — the ECB reused a file name.
  Step 3 tells you which coin it really shows; the other goes on our own
  address.
- *Picture address differs* / *Volume differs* — look, then decide with the user.
- *Not handled automatically* — a joint euro-area issue; see Joint issues below.

### 3. Check every picture by eye

```bash
python3 .claude/skills/update-coin-catalog/scripts/fetch_images.py --plan tmp/updates/cc_<year>.json --out <scratchpad>/review-<year>
```

Read each `sheet-N.jpg` it writes and compare every picture with its feature
text: country name, year and subject on the coin. This step is not optional.
In the 2025 update the ECB page had two Portuguese pictures swapped and had
overwritten a Monaco picture with a different coin; both were already wrong on
the live site and only looking found them.

When a picture is wrong, edit the plan by hand:

- The right ECB file exists under another coin → set `image` to that file for
  both coins (in `coins`, and in `add` or `update`), set status `fix` for an
  existing coin, and record why in `data/catalog_exceptions.json` so the next
  run does not flag it again.
- No correct ECB file exists → set `image` to our own address and `"own": true`;
  for an existing coin add `{"id": ..., "image": ...}` to `update` and set
  status `fix`.
- Add a `notes` entry (`title`, `body`) describing the problem in plain words;
  it is shown at the top of the review page.

Re-run `fetch_images.py` after editing so the thumbnails match the plan.

### 4. Review page — GATE

```bash
python3 .claude/skills/update-coin-catalog/scripts/build_review.py catalog --plan tmp/updates/cc_<year>.json --out <scratchpad>/review-<year>
```

Publish the printed file list with `mcp__claude-artifacts__publish_files`
(title as printed, icon `table`). Give the user the link, the counts (on the
ECB page, already in the catalog, to add, to fix, on our own picture), and any
problem found. Ask whether to write these rows to `data/catalog.csv`. Stop.

### 5. Write the catalog (after approval)

```bash
python3 tools/catalog_apply.py --changes tmp/updates/cc_<year>.json --dry-run
python3 tools/catalog_apply.py --changes tmp/updates/cc_<year>.json
```

It aborts without writing if any existing ID would change or vanish, on a
duplicate ID, an empty image or a non-integer volume. If it aborts, fix the
plan; never work around it.

### 6. Placeholders

```bash
python3 .claude/skills/update-coin-catalog/scripts/prepare_image.py placeholders --plan tmp/updates/cc_<year>.json
```

Every coin on our own address gets a copy of `placeholder.jpg` under its coin
ID in the site repo, so the address works from the first release. Add a row per
new file to `images/coins/SOURCES.md` with status `placeholder`. Do this before
researching: a coin must never go live pointing at a file that does not exist.

### 7. Research the missing pictures — GATE

For each coin on a placeholder, find a real picture. `references/photo-research.md`
lists where to look and how to judge a candidate. For each one found:

```bash
python3 .claude/skills/update-coin-catalog/scripts/prepare_image.py crop --src <downloaded file> --out <scratchpad>/final/<coin ID>.jpg
```

Read the cropped file to confirm it shows the right coin. Write the candidates
file described at the top of `build_review.py`, then:

```bash
python3 .claude/skills/update-coin-catalog/scripts/build_review.py photos --candidates <file> --out <scratchpad>/photos-<year>
```

Publish it (icon `image`), say what was found and from where, state plainly
whether these are photos or design drawings and that the licence was or was
not checked, and ask whether to replace the placeholders. Stop. Coins with
nothing usable keep the placeholder; list them.

### 8. Install approved pictures

```bash
python3 .claude/skills/update-coin-catalog/scripts/prepare_image.py install --src <scratchpad>/final/<coin ID>.jpg --id <coin ID>
```

Update that coin's row in `SOURCES.md` (what it is, source link, date). The
catalog does not change: the address was final from step 2.

### 9. Build and check locally

```bash
python3 .claude/skills/update-coin-catalog/scripts/publish_to_site.py
```

This regenerates `catalog.js`, aborts if any ID was lost, copies the file to
`data/catalog.js` and the site's `js/catalog.js`, and bumps the `?v=<date>` on
the catalog `<script>` in the site's `index.html`. The bump matters: browsers
keep `catalog.js` for four hours, and without a new address returning visitors
(including the logged-in user) keep seeing the old catalog.

It also writes the `euroCatalogInfo` line at the end of the site's
`js/catalog.js`, which the page footer shows as "Catalog updated <date> ·
<n> coins added · <total> coins in total". Never edit that line by hand:
additions on the same day add up, and a fix-only release moves the date and
keeps the last addition. Check the footer line in the local check below.

Then serve the site (`python3 -m http.server 8765 --bind 127.0.0.1` in
`../myeurocoins-site`, in the background) and open it in Chrome. Confirm the
total coin count, the year's group count, and that every picture of that year
loads. Pictures on our own address point at production, so test those against
`http://127.0.0.1:8765/images/coins/...` instead. Stop the server and close the
tab afterwards.

### 10. Report — GATE

Say what changed in each repo and that nothing is committed. Commit, push, PR
and merge only as far as the user asks, each time:

- `coins2025`: `data/catalog.csv`, `data/catalog.js`, `data/catalog_exceptions.json` if changed. Leave `.DS_Store` out.
- `myeurocoins-site`: `js/catalog.js`, `index.html`, `images/coins/`. The catalog and its pictures go in the same PR, so no coin is live before its file.
- Merging the site PR to `main` is the production release. The deploy takes
  about a minute. Confirm it in this order, because the CDN caches whatever it
  serves for a given address for four hours:
  1. Poll the page (`https://myeurocoins.org/?c=<random>`) until it contains
     the new `js/catalog.js?v=<new version>` tag.
  2. Poll the catalog under a throwaway address
     (`/js/catalog.js?probe=<timestamp>`) until it has the new coins.
  3. Only then request `/js/catalog.js?v=<new version>` and check it.
  Never request the versioned address, or a new file under `/images/coins/`,
  before the deploy is live: the CDN would store the old catalog (or a "not
  found") under that address and serve it to every visitor. That happened in
  the 2026 release and needed a second version bump and PR to fix. If it
  happens again, bump the version by hand in `index.html` and release again.
- After that, check each new file under `/images/coins/` returns 200 and open
  the year's group in Chrome.
- Merging `coins2025` `develop` to `main` does not deploy anything by itself,
  but check how many unrelated commits ride along and tell the user first.

## Checking a year that is already in the catalog

"Is anything missing for 2023?" is the same workflow: read the page, plan,
check the pictures. If the plan adds nothing, say so and stop; no review page
is needed. Compare the description text too. The old scraper left some
features empty or cut short (2023 had Luxembourg with no text and Spain's
"UNESCO: Cáceres" stored as "UNESCO"), and the planner cannot see these
because it matches on that same text; an existing coin whose feature is empty
shows up as a new coin plus a "not found on the ECB page" note.

## Correcting a description

A wrong or empty `feature` on an existing coin can be corrected, but only with
the user's approval for those specific coins, because the tools treat the
description as fixed by default:

```bash
python3 tools/catalog_apply.py --changes <file with {"id", "feature"} updates> --allow-feature-fix --dry-run
python3 .claude/skills/update-coin-catalog/scripts/publish_to_site.py --feature-fixed <coin ID> [<coin ID> ...]
```

The ID never changes. Copy the ECB's wording exactly.

## Regular (non-commemorative) coins

New national designs are rare (a country joining the euro, a new monarch or
pope). Only check them when the user asks. Existing rows show the pattern, for
example `RE2026BGR-A-RE1-200` with series `BGR-01`; the middle part counts the
country's design series, the last three digits are the value in cents. The same
rules apply: plan, check pictures, review page, approval, `catalog_apply.py`.

## Joint issues

When all euro countries issue the same commemorative, the ECB shows one box
titled "Euro area countries" with a carousel of one picture per country. The
catalog has one row per country, with a three-letter code instead of `CC<n>`:
`CC2022AUT-A-ERA-200`, series `CC-2022-ERA` (Erasmus), earlier `TOR`, `EMU`,
`TYE`, `EUF`. `plan_update.py` flags these and leaves them out. Agree the
three-letter code with the user, read the per-country pictures from the
carousel, and add the rows to the plan's `add` and `coins` by hand.

## After a later picture replacement

Replacing a placeholder months later is a site-only change: steps 7 and 8, then
commit, PR and merge when asked. No catalog change and no version bump are
needed, but returning visitors may see the placeholder for up to four hours,
because pictures are cached that long.
