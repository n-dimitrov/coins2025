# Reading an ECB commemorative year page in Chrome

Page: `https://www.ecb.europa.eu/euro/coins/comm/html/comm_<year>.en.html`

Each coin is a `div.box` with the country in an `h3` and paragraphs labelled
`Feature:`, `Issuing volume:`, `Issuing date:`. The page lists the newest coin
first. A page that does not exist yet (a future year) has no boxes.

## Step 1: collect into the page

Run with `mcp__claude-in-chrome__javascript_tool` after navigating:

```js
const boxes = [...document.querySelectorAll('div.box')];
const get = (b, label) => {
  const p = [...b.querySelectorAll('p')].find(p => p.querySelector('strong') && p.querySelector('strong').textContent.includes(label));
  return p ? p.textContent.split(':').slice(1).join(':').trim() : '';
};
window.__coins = boxes.map(b => ({
  country: (b.querySelector('h3') || {textContent: '?'}).textContent.trim(),
  feature: get(b, 'Feature'),
  volume: get(b, 'Issuing volume'),
  date: get(b, 'Issuing date'),
  image: (b.querySelector('img') || {getAttribute: () => ''}).getAttribute('src'),
  images: [...new Set([...b.querySelectorAll('img')].map(i => i.getAttribute('src')))].length,
}));
document.title + ' | coins: ' + window.__coins.length
```

## Step 2: read it back in slices

The tool cuts results off at roughly 1,400 characters, so ask for a few coins
at a time and check each reply is not marked `[TRUNCATED]`:

```js
JSON.stringify(window.__coins.slice(0, 5))
```

Continue with `slice(5, 10)` and so on until all coins are read. Several slice
calls can go in one message.

## Step 3: save

Write the coins, in page order, to `tmp/updates/ecb_<year>.json` as a JSON list
of `{"country", "feature", "volume", "image"}`. Keep `image` exactly as the
page gives it (for example `comm_2026/Monaco_resize540p.jpg`); the planner
resolves and encodes it. Copy feature text exactly, including typographic
quotes and dashes, because it is matched against the catalog and shown on the
site.

## Things to watch

- `images` greater than 1 means a carousel: a joint issue with one picture per
  country (see Joint issues in SKILL.md).
- An image name containing `placeholder_coming_soon` means the ECB has no
  picture yet; the planner puts that coin on our own address.
- The ECB uses "Vatican" where the catalog says "Vatican City"; the planner
  maps it.
- The ECB page lags. Late-year coins can be missing for months, so a year is
  worth re-checking later; a re-run only adds what is new.
- Count check: the number of coins saved must equal the count from step 1.
