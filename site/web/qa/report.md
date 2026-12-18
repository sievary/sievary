# Sievary website QA

## Responsive layout review, December 18, 2026 UTC

Checked a local build in a standard LibreWolf window. A manual preview used frames at 320, 375, 430, 513, 660, 768, 865, 930, 1024, 1056, 1088, 1280 and 1440 CSS pixels. All ten sampled routes fit the viewport at every width. The sample included home, ledger, process, contribute, SV-0003, SV-0052, SV-0069, the review queue, the target registry and the missing-page screen. Long source lines and wide reference tables can scroll inside their own regions.

- In a second pass, Chromium and LibreWolf displayed home and SV-0052 in both themes at 320, 360, 390, 768, 1024, 1440 and 1920px. All 56 layouts fit their frames. Gate links and footer controls measured at least 24px in both dimensions, including when a scrollbar reduced the available width.
- The chart's count and percentage labels had no intersecting text boxes after the change. At 320px the MDASH counts of 55 and 99 were legible separately.
- At phone widths, the Rejected filter opened a list beginning with SV-0003 and its G4 link jumped to prior-art evidence. Searching for `boxcar` at 375px opened SV-0052.
- Axe 4.14.1 reported zero violations in 12 scans of the homepage, ledger, SV-0052, process, contribute and review queue in light and dark themes. The checker left SVG labels and a long code token for manual contrast review. The chart text has contrast ratios of 21.0 and 16.45 against the two backgrounds. The token has ratios of 6.8 and 9.54 against the code background. These checks cover the sampled pages and interactions.
- The build generated 85 HTML pages. Pagefind indexed 84 content pages and omitted the error page. Astro checked 24 files with zero errors, warnings or hints. All 1,704 internal links resolved. Nu 26.12.17 returned no markup diagnostics with CSS parsing output filtered as described below.
- Compared with the preceding release, the 69 case pages kept the same titles, 690 gate states, 846 evidence links and code samples.

## Original preview

Checked December 5, 2026 on a private loopback preview. No candidate data went to a hosted validator.

| Check | Result |
| --- | --- |
| Frozen-lockfile build | 41 generated pages |
| Internal links and anchors | 728 checked, zero missing |
| Astro type check | 23 files, zero errors, zero warnings, five hints |
| Nu HTML and SVG markup | Zero diagnostics with CSS parser output filtered |
| Axe in LibreWolf 160.0.1 | Six pages in each theme, zero rule violations across 12 scans |
| Search in LibreWolf | Ctrl+K opened search. Searching for `SV-0017` and selecting its result opened the candidate directly. |

The six scanned routes were home, ledger, SV-0001, process, contribute, and the intake guide. The QA harness applied the site's existing color-scheme rules and recorded the computed page background with each run. The light scans measured `rgb(255, 255, 255)` and the dark scans measured `rgb(18, 19, 20)`.

Before repair, axe flagged the compact search button's visible shortcut text and the chart's named SVG groups. The compact button now keeps its keyboard shortcut with a search-only label. The chart has an accessible table with the same study counts and percentages. Its plotted labels inherit the page text color. Axe left their SVG contrast for manual review in both themes. The source tokens give text-to-background ratios of 21.00:1 in light and 16.45:1 in dark. The HTML fixes cover unique calibration IDs, grouped evidence labels, the headingless ledger wrapper, the SVG font property, and the nested Markdown fence in the report template.

The HTML and link run used `8b26348f094e31174b23d326a0c88ef33b7c3f1f` with the QA repairs. The browser comparison used `50d41052fb52e630b626c0350af96ae0bebd664a` with the search, chart, evidence and guide repairs for the second pass. Running the Nu checker with CSS diagnostics enabled returned 292 CSS diagnostics, including `@container`, view transitions, `translate` and `interpolate-size`.

Lighthouse was not run because this workspace requires a standard browser with remote debugging off. The built home HTML is 75,219 bytes uncompressed and 15,358 bytes with gzip. This measurement covers the HTML document only.

## Run again

Build [the Astro preview](../../README.md) first. Use local copies of the Nu checker JAR and axe's `axe.min.js`. This audit used Nu 26.11.28 and axe-core 4.14.1. [Nu releases](https://github.com/validator/validator/releases) · [axe-core releases](https://github.com/dequelabs/axe-core/releases)

```sh
cd site/web
qa/run.sh static /path/to/vnu.jar
qa/run.sh browser /path/to/axe.min.js /tmp/sievary-axe.jsonl
```

Open the printed loopback address in a standard graphical browser. Append `?qa-theme=light` or `?qa-theme=dark` to each route and select **Run accessibility audit**. Each activation appends a JSON line with the route, theme, viewport, violations, and rules needing manual review. Stop the QA server with Ctrl+C.

The static command checks link destinations and validates markup. To also collect Nu's CSS diagnostics, run `vnu.jar` with `--format json` over the `.html` files in `dist/` without the `--filterpattern` flag.

## Public site, December 17, 2026

The project path is `/sievary/`. Build from the repository following the site README and run the static checks above. The final build had 85 pages, 1,703 internal links, no missing destinations, no Nu markup diagnostics with the CSS filter, and no Astro errors, warnings or hints.

In LibreWolf, the 320 px and 390 px homepage previews kept the header, links and sieve within the viewport. On the desktop layout, searching for SV-0052 ranked its case first and opened the correct project path after the Pagefind base and weights were set. Axe 4.14.1 reported zero violations on the homepage, ledger and SV-0052 in light mode during review. Its contrast check left 20 chart labels and one partially obscured code token for manual review. This sample does not certify every page, theme or viewport.
