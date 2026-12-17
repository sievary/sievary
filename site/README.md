# Sievary local preview

The site is a read-only view of Sievary's scientific correctness review. Reviewers can search the ledger, open a claim, and inspect gate evidence. Contributors can find starter tasks, intake questions, and the review standard.

## Astro preview

From the repository root, with Python 3.12+, Node 22.23.4 or newer, and pnpm:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -e pipeline
cd site/web
pnpm install --frozen-lockfile
pnpm build
pnpm check
pnpm check:links
pnpm preview --host 127.0.0.1
```

Open the loopback URL printed by `pnpm preview` under `/sievary/`. It uses port 4391 when that port is free. Run `pnpm exec astro preview stop` from `site/web` to stop it. `pnpm build` refreshes the ledger and calibration snapshot, renders the pages into `site/web/dist/`, and builds the Pagefind index. The [design specification](web/DESIGN.md) describes the interface.

## Python preview

From the repository root with Python 3.12+ and the pipeline installed:

```sh
python -m venv .venv                         # first-time setup
.venv/bin/python -m pip install -e pipeline -r site/requirements.txt  # first-time setup
.venv/bin/python site/build.py
.venv/bin/python -m http.server 8917 --bind 127.0.0.1 --directory site/_build
```

Open `http://127.0.0.1:8917/`. Build again after a candidate or receipt changes. The preview replaces its generated files and removes obsolete candidate pages on rebuild. Project guides and templates are rendered from an explicit list of repository files using Markdown-it-py with raw HTML disabled. Use `--candidates` to point a build at a different candidate collection and `--output` for a separate generated directory.

### Status and evidence

- The pipeline's ledger supplies current status, gate verdicts, and freshness. The builder checks SHA-256 hashes for the candidate metadata and evidence snapshots before rendering them.
- Gate totals count current pass verdicts. Attempt details show the earlier declaration and whether it still matches its inputs. Raw subprocess transcripts stay in the checkout.
- The project standard explains owner approval. The early pipeline displays when technical review is complete and owner review is required. It verifies no owner decisions yet.
- The homepage separates calibration cases from submissions. The ledger includes both. The Process page shows observed failures and denominators for conclusive verdicts among known-outcome cases. Inconclusive runs are listed separately. Historical fixes can fail the current-main check for the right reason.

### Verification and design

```sh
.venv/bin/python -m unittest discover -s site -p 'test_*.py' -v
```

The cream ledger and dark green header distinguish the records from the entry point. Large serif headings lead into compact lists and source details. Status colors also have text labels, search progressively enhances the server-rendered ledger, and the mobile layout places claims first. The build works without browser requests to font or analytics services.

The unmodified IBM Plex Serif font is distributed under the included SIL Open Font License. The exact input is available at the [pinned IBM source](https://github.com/IBM/plex/blob/ba3013d72a8419a22c758cc51c44e04ac7ea565b/packages/plex-serif/fonts/complete/woff2/IBMPlexSerif-Regular.woff2).
