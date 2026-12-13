# Finding a picture for a coin the ECB shows without one

## Where to look, in order

1. **European Commission euro coin pages.** This is where all four missing 2025
   pictures were found. The list is at
   `https://economy-finance.ec.europa.eu/euro/euro-coins-and-notes/euro-coins/commemorative-coins_en`
   (50 per page, `?page=N`). Each coin has its own page under
   `.../commemorative-coins/<slug>_en` with the issuing country, one picture
   and usually a link to the Official Journal notice.
   - Two countries often issue coins with the same subject (Italy and the
     Vatican both had "Jubilee 2025"), giving slugs like `jubilee-2025` and
     `jubilee-2025-0`. Read the issuing country on each page before using it.
   - The picture shown is a resized style
     (`/sites/default/files/styles/embed_large/public/<yyyy-mm>/<file>`). The
     original is at `/sites/default/files/<yyyy-mm>/<file>`.
   - From a tab on that site, `fetch()` of the coin pages works from the
     JavaScript tool, which is quicker than navigating to each.
   - The site answers 429 when asked too fast. Pause 20 seconds and retry.
2. **EU Official Journal** (eur-lex.europa.eu), "New national side of euro
   coins intended for circulation". The notice carries the design drawing.
3. **The issuer**: the national central bank or mint; for the Vatican and
   Monaco, their coin offices.
4. **Wikimedia Commons**, only when the file page states a licence that allows
   reuse. Its search is poor for recent coins.
5. **Collector sites** only to learn what the coin looks like. Their photos are
   usually copyrighted; do not copy them.

## Judging a candidate

Open the picture and read the coin: issuing country, year and subject must all
match the catalog row. Reject mock-ups with watermarks, pictures of the coin in
packaging, and anything under about 300 px across the coin.

Say what kind of picture it is. Commission and Official Journal pictures are
design drawings, more graphic than the ECB's photographs; the user accepted
these for 2025, but it should be stated on the review page each time.

## Licence

Record the source page for every picture in `images/coins/SOURCES.md`. Unless
you actually read the reuse terms for that picture, tell the user the licence
was not checked. Do not describe a picture as free to use on the strength of it
being on an official site.

## Preparing the file

`prepare_image.py crop` cuts the picture to the coin, pads it square and
resizes to 540 × 540 JPG, the size of the ECB pictures. It assumes a white or
near-white background; if the background is coloured or the coin is not
centred, crop by hand with PIL and read the result before using it.
