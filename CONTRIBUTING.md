# Maintaining this repo (`asuramaya/asuramaya`)

This single repo is **both**:
- the **GitHub profile README** (`README.md`, renders on github.com/asuramaya), and
- the source for **asuramaya.com** — a Cloudflare Worker (`worker/index.js`), not GitHub Pages. Static files live in `public/` (Workers Assets); the same Worker also carries a live-visitor-count API under `/api/*` (currently unused by the front-end — see below).

No build step, no dependencies for the site itself. Edit, then ship it yourself:

```bash
scripts/deploy.sh
```

That regenerates `public/resume.pdf`, `public/resume.docx`, and the cover
letter's `public/cover-letter-forward-deployed-engineer.{pdf,docx}` from
their own current sources, then runs `wrangler deploy`. All four are baked
snapshots, not source — nothing keeps any of them in sync with their
`.html`/`.md` source automatically otherwise, and they *will* go stale the
moment you edit the source copy without regenerating them. If nothing
changed, every render step here is a harmless no-op; bare `wrangler deploy`
still works, it just won't touch any of them.

- `scripts/render_resume_pdf.py` — headless-Chrome print. Needs
  Chrome/Chromium and the `websockets` Python package on your machine. This
  is the **primary** download: it preserves exact visual fidelity, and its
  font/text-layer has been specifically hardened and tested against real
  ATS text extraction (see the script's own comments for why — Type 3 font
  embedding, letter-spacing, bullet-marker detachment were all real bugs
  found and fixed here).
- `scripts/render_resume_docx.py` — parses `resume.html` with BeautifulSoup
  and rebuilds it as a native DOCX via `python-docx`, using real Word
  Heading/List Bullet styles. This is a **secondary** download: some older
  ATS installs (Taleo specifically) parse DOCX more reliably than any PDF,
  but it doesn't preserve the site's visual design the way the PDF does.
  Needs a dedicated venv (`python-docx` isn't as clean an apt-package match
  as `websockets`/`beautifulsoup4` were on this box):
  ```bash
  python3 -m venv --system-site-packages scripts/.venv
  scripts/.venv/bin/pip install python-docx
  ```
  `scripts/deploy.sh` runs it automatically if that venv exists, and just
  warns (not blocks) if it doesn't.

That's the whole deploy — there's no CI push-to-deploy yet. GitHub Pages for this repo is deliberately **off** (it can't serve `public/`'s layout anyway); `git push` updates the source of truth but does **not** touch the live site.

### Cover letter (`public/cover-letter-forward-deployed-engineer.pdf`/`.docx`)

`public/cover-letter-forward-deployed-engineer.md` is the source of truth
for a generic, reusable cover letter (only the date/hiring-manager/company
need filling in per application). `scripts/render_cover_letter_pdf.py` and
`scripts/render_cover_letter_docx.py` parse the body paragraphs straight
out of that file and wrap them in a proper letter layout (name/contact
header, a generic "Dear Hiring Team," salutation, sign-off), same pattern
as `resume.html` feeding `resume.pdf`/`resume.docx`, same font hardening
reused from the resume's PDF pipeline. Edit the letter in the `.md`, then
rerun both scripts (the DOCX one needs `scripts/.venv`, same as
`render_resume_docx.py` above) — or just run `scripts/deploy.sh`, which
does this automatically now alongside the resume. Lives in `public/`
next to the resume files, so it's a directly downloadable (if unlinked)
asset on the live site, same as `resume.pdf`; nothing in the site's nav
currently links to it.

`cover-letter-template.md`, by contrast, stays at the repo root — it's the
reusable *skeleton* for drafting a new letter from scratch (full of
`[BRACKETS]` and track-choice notes), not a finished document, so it isn't
meant to be served or downloaded.

---

## Adding / featuring a project

asuramaya.com has **three** sections now, each with a different job:

- **Work** — the actual live apps, embedded and running right in the page (see below). Not screenshots — the real thing.
- **Experience** — static, hand-written (resume/skills, synced from `resume.html`). Not repo-driven.
- **Activity** — **fully automatic and uncapped**, the "whatever's actually moving right now" surface. Two widgets, same data source: a full-card carousel (every public repo, with its README preview image) and, below it, a one-line-per-repo commit ticker. Neither is curated or capped.

### Work — embedded live apps, not screenshots

`LIVE_APPS` in `public/index.html`'s script is an ordered array of `{ key, label, url }`,
rendered as a horizontal scroll-snap carousel — one card per entry, each with
its own iframe. Every card's iframe uses native `loading="lazy"` (not custom
polling) so scrolling near a card is what loads it; nothing preloads a
neighbor, which matters for a room-based embed like handlingtheloop that
would otherwise show two simultaneous "peers" of itself. Cards also fade +
rise into view via `IntersectionObserver` the first time they're scrolled
into sight (once, not on every re-entry). Add an entry and a card appears
automatically — no separate tab-bar logic to maintain.

Each card has a restrained expand button; clicking it reparents that card's
*actual* iframe (not a second copy) into a large centered modal — scale+fade
transition, backdrop blur, real Fullscreen API on request, Esc/backdrop/close
to leave. Reparenting reloads the embed once each way, which is an accepted
tradeoff for a show-off embed.

**Only embed a project's already-public, edge-deployed build** (e.g.
hector-vector.com, hcirnieh.com) — never a `localhost`-only desktop/companion
app; those need the owner's own GPU/weights and can't run for a visitor.
Before adding one, confirm it doesn't block framing:

```bash
curl -sI https://the-app.example.com | grep -i "x-frame-options\|content-security-policy"
```

No output means no restriction (the current default for both hector-vector.com
and hcirnieh.com — checked 2026-07-13). If either header is present and
excludes `asuramaya.com`, that repo's own deploy config needs a
`frame-ancestors` fix first — that's a change to *that* project, not this one.

### Activity — automatic, uncapped, nothing to maintain

On load, every public, non-fork, non-archived repo under the owner is fetched
**once** and used for both widgets in this section:

1. **The carousel** gets a full card per repo — description, topics, stars, language, last-push, and a README preview image (the first PNG/JPEG/GIF/WebP in that repo's `README.md`, status badges skipped; relative paths resolve against the default branch). A repo whose README has no image shows a **"missing image" placeholder** — fix it by adding one, ideally a real screenshot rather than a logo/mascot.
2. **The ticker** gets that repo's single latest commit, merged with everyone else's and sorted by recency — one line per repo. Bot/noise commits (`chore(deps):`, `bump `, `[bot]`, etc.) are filtered by `isNoise()`.

Push to any public repo and it appears in both places on the next load — nothing to edit, nothing to feature. That's deliberate: this section exists to show total breadth and cadence, not a curated best-of.

> README previews are fetched from `raw.githubusercontent.com` (a CDN), so they do **not** count against the GitHub API rate limit. The per-repo commit fetch does — budget ~1 call per repo per fresh (non-cached) load.

### The "Selected Work" list in `README.md` — manual ✍️

The profile README is hand-curated prose, separate from the site. To add a project, add one bullet to the
**Selected Work** list, matching the existing style:

```markdown
- [`repo-name`](https://github.com/asuramaya/repo-name) — one-sentence description of what it does and why it matters.
```

Keep it to a single sentence; lead with the concrete capability.

---

## Where the site logic lives (`public/index.html`)

All inside the inline `<script>` IIFE near the bottom:

- `OWNER`, `STORAGE_KEY`, `CACHE_TTL_MS` — config at the top of the IIFE.
- `fetchData()` — pulls `users/<OWNER>/repos?sort=pushed` **once** (every public, non-fork, non-archived repo) and builds both `repos` (with README images, for the carousel) and `items` (one latest commit per repo, sorted by recency, for the ticker) from the same set — nothing is filtered down further.
- `cardHtml(m)` / `buildCards(repos)` — render the carousel's cards purely from repo metadata.
- `render(repos, items)` — builds cards, then inits the pixel-media effect and the carousel (must run **after** cards exist), then renders the ticker.
- `load()` — cache-first (30 min), serves a stale cache on API failure, and falls back to a "Projects on GitHub" card if there's no data at all (GitHub's unauthenticated limit is 60 req/hr per IP — this now costs ~1 call per repo for the ticker, so it scales with total repo count).
- `initLiveApps()` — builds the Work carousel cards, the scroll-reveal, and the expand/fullscreen modal (see above).

**If you change the cached data shape, bump `STORAGE_KEY`** (e.g. `-v7` → `-v8`) so visitors don't read an incompatible cache.

## The live-visitor count (`worker/index.js`)

A small Durable Object (`MayasabhaPulse`) tracks how many tabs are currently
open on the site — each open tab POSTs `/api/heartbeat` with a random
per-tab id every 20s; a tab that's gone quiet for 45s ages out. `GET /api/count`
reads it without recording a beat. Same origin as the site (no CORS to
manage), no cookies, no data beyond an ephemeral in-memory random id (never
persisted, nothing to clean up when a tab closes — it just stops beating and
ages out).

Originally wired into Work as "N people here right now," which read as
redundant next to apps that are obviously already live and running — pulled
from there, but the Worker binding and DO were left in place rather than
torn out. Now surfaced instead in the hero, in `#hero-stat-pulse` next to
`#hero-stat-push`'s "last push" line (`initPulse()` in `public/index.html`,
started from `start()`) — one more real, live number in a spot that isn't
already saying the same thing another way. If you ever move this off a
single shared DO instance (`getByName('mayasabha')`), re-read the Durable
Objects skill first — the current shape is deliberate (one hall, one
counter), not an oversight.

## Verifying changes

```bash
# extract the inline script and syntax-check it
python3 - <<'PY'
import re; html=open("public/index.html").read()
open("/tmp/site.js","w").write(re.search(r"<script>\s*(\(function\(\).*?)</script>", html, re.S).group(1))
PY
node --check /tmp/site.js
node --check worker/index.js

# validate the Worker config + bindings without deploying anything
wrangler deploy --dry-run
```

Then `scripts/deploy.sh` and check the live site — there's no staging environment yet.
