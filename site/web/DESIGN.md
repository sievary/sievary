---
version: alpha
name: Sievary
description: A sectioned drawing of a test-sieve stack that is also the live ledger of claimed bugs.
colors:
  primary: "#D6A83E"
  secondary: "#000000"
  tertiary: "#8D969B"
  neutral: "#FFFFFF"
  light:
    paper: "#FFFFFF"
    ink: "#000000"
    muted: "#51585C"
    steel: "#8D969B"
    rule: "#D9DEE1"
    tint: "#F1F3F4"
    brass: "#D6A83E"
    brass-pale: "#F6E7BF"
  dark:
    paper: "#121314"
    ink: "#F1F1EF"
    muted: "#A8AFB3"
    steel: "#6F797E"
    rule: "#2B3033"
    tint: "#1A1C1E"
    brass: "#C0953A"
    brass-pale: "#3A2F17"
  code:
    literal-light: "#6D4F0C"
    comment-light: "#5F686D"
    inserted-light: "#1E6A2F"
    deleted-light: "#A5301E"
typography:
  title:
    fontFamily: Atkinson Hyperlegible Next
    fontSize: 52px
    fontWeight: 750
    lineHeight: 1.08
    letterSpacing: 0em
  title-phone:
    fontFamily: Atkinson Hyperlegible Next
    fontSize: 34px
    fontWeight: 750
    lineHeight: 1.08
  section:
    fontFamily: Atkinson Hyperlegible Next
    fontSize: 22px
    fontWeight: 750
    lineHeight: 1.2
  body:
    fontFamily: Atkinson Hyperlegible Next
    fontSize: 17px
    fontWeight: 400
    lineHeight: 1.55
    fontFeature: '"tnum" 1'
  small:
    fontFamily: Atkinson Hyperlegible Next
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.4
  code:
    fontFamily: Atkinson Hyperlegible Mono
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.55
rounded:
  none: 0px
  sm: 3px
  md: 4px
spacing:
  gutter: 16px
  row: 42px
  band: 56px
  wrap: 1240px
components:
  page:
    backgroundColor: "{colors.neutral}"
    textColor: "{colors.light.ink}"
  page-dark:
    backgroundColor: "{colors.dark.paper}"
    textColor: "{colors.dark.ink}"
  secondary-text:
    textColor: "{colors.light.muted}"
  secondary-text-dark:
    textColor: "{colors.dark.muted}"
  divider:
    backgroundColor: "{colors.light.rule}"
  divider-dark:
    backgroundColor: "{colors.dark.rule}"
  wire:
    backgroundColor: "{colors.light.steel}"
  wire-dark:
    backgroundColor: "{colors.dark.steel}"
  code-literal:
    backgroundColor: "{colors.light.tint}"
    textColor: "{colors.code.literal-light}"
  code-comment:
    backgroundColor: "{colors.light.tint}"
    textColor: "{colors.code.comment-light}"
  code-inserted:
    backgroundColor: "{colors.light.tint}"
    textColor: "{colors.code.inserted-light}"
  code-deleted:
    backgroundColor: "{colors.light.tint}"
    textColor: "{colors.code.deleted-light}"
  code-block:
    backgroundColor: "{colors.light.tint}"
    textColor: "{colors.light.ink}"
  code-block-dark:
    backgroundColor: "{colors.dark.tint}"
    textColor: "{colors.dark.ink}"
  sieve-frame-dark:
    backgroundColor: "{colors.dark.brass}"
    textColor: "{colors.light.ink}"
  value-expected-dark:
    backgroundColor: "{colors.dark.brass-pale}"
    textColor: "{colors.dark.ink}"
  sieve-frame:
    backgroundColor: "{colors.light.brass}"
    textColor: "{colors.light.ink}"
    rounded: "{rounded.none}"
  grain-retained:
    backgroundColor: "{colors.light.ink}"
  grain-waiting:
    backgroundColor: "{colors.light.paper}"
    textColor: "{colors.light.ink}"
  form-box:
    backgroundColor: "{colors.light.paper}"
    textColor: "{colors.light.ink}"
    rounded: "{rounded.md}"
  value-expected:
    backgroundColor: "{colors.light.brass-pale}"
    textColor: "{colors.light.ink}"
  tooltip:
    backgroundColor: "{colors.light.ink}"
    textColor: "{colors.light.paper}"
    rounded: "{rounded.md}"
---

# Sievary design

## Overview

Sievary is a public review pipeline for claimed bugs in scientific Python libraries. Its readers are maintainers deciding whether to trust a report, contributors deciding whether to submit one, and the owner deciding what to sign. They come to check facts, so every page leads with real data and states its finding in the title.

The site borrows from one physical object: a **stack of test sieves** as used in a materials lab. Ten gates are ten sieves, coarse at the top and fine at the bottom. Each claim is a grain that rests on the first gate it has not passed. The pan at the bottom holds what was sent upstream. The home page draws that stack as a **sectioned elevation**, the way an engineering drawing shows an object cut in half. The cut brass frame walls carry section hatching. Each sieve's woven wire is drawn in cross-section, and its pitch shrinks gate by gate. The drawing is the ledger, not decoration: every grain is a link, and every bar beside it is a count.

Everything else follows from that object: brass and steel for colour, the drawing conventions for fills (solid, hatched, open), lab test sheets for the case pages, and the plain, exact voice of a lab report.

## Colors

- **Paper and ink.** True white `#FFFFFF` and true black `#000000`. Near-black stand-ins (`#0B0B0B`, `#111`) are a documented generated-design tell, so we use the real thing.
- **Brass** `#D6A83E` is the colour of a test-sieve frame. It appears as material (frame walls, the lid, the pan floor), as the "passed" fill, and as the selection colour. It is never a gradient, a glow or text colour.
- **Brass pale** `#F6E7BF` marks the correct value next to a wrong one, and the floor of the pan.
- **Steel** `#8D969B` and **rule** `#D9DEE1` are for wire, borders and dividers. **Muted** `#51585C` is secondary text and passes 7:1 on white.
- **Tint** `#F1F3F4` separates code blocks, search results on hover and empty bar tracks from paper.
- **States are fills, not hues.** Retained is solid ink, unresolved is ink hatching at 45°, waiting is open paper and passed is brass. All four work in greyscale and for colour-blind readers.
- Red and green appear only inside code diffs, where readers expect them.
- **Dark theme** is the same drawing at night: paper `#121314`, ink `#F1F1EF`, brass a step darker so black lines on it still read.

## Typography

- **One family in two cuts.** Atkinson Hyperlegible Next does all the reading: titles at 750, body at 400. It was drawn for low-vision readers, so letters that are easy to confuse (1, l and I; 0 and O) are made distinct. That suits a site that quotes numbers and identifiers.
- Atkinson Hyperlegible Mono is used **only for code**: reproducers, diffs, function names, hashes, commit ids. It is never used for labels, eyebrows or figures.
- Figures use tabular numerals in the text face, so columns align without switching to mono.
- **Sizes.**
  - Page titles use 52px on desktop, 44px at intermediate widths and 34px on phones. Long case titles use 36px, 32px and 28px.
  - Section heads: 22px.
  - Body: 17px.
  - Small: 14px, and nothing smaller than 13px.
  - Sizes step at breakpoints. They never scale with viewport width.
- **Tracking stays at 0.** The face has generous spacing on purpose, so we do not tighten it.
- Headings are sentence case and state their point ("Every claim, including the ones that failed").

## Layout

- The header, content and footer share a 1240px limit and a gutter of at least 16px. Wide bands use 56px of vertical padding on each side, reduced to 32px on phones. Compact bands use 24px and 16px respectively.
- **Home page.** At 68rem and above, the title and links sit beside the submission summary and test results. The legend sits above the sieve. Each row expands to fit its claims. Bars count submissions that passed every gate up to and including that row. A zero count leaves the track empty.
- **Case pages.** The grain sits beside the claim ID so the title has the full line. The claim, reproducer, patch, report and evidence log sit beside a 20rem data sheet. The sheet moves below the evidence at 980px and stops sticking to the screen at heights up to 760px.
- **Small screens.** Keep the gate and footer links at least 24px in each direction. Keep the brand and search together, with navigation on a second line at 32rem and below. Use gate codes with accessible names, short tallies and grains with larger touch targets. The ledger switches to stacked rows below 66rem. Reviewers and calibration cases have labelled fields when the tables would be too wide. Only long code blocks and source tables should scroll horizontally. Check the page down to 320px.

## Elevation & Depth

None. There are no shadows, no blur and no layered cards. Depth exists only inside the drawing, through section hatching and the stacked frames. Panels are separated by 2px ink borders or by space.

## Shapes

- Corners are square in the drawing (frames, grains' bounding boxes, gate cells). Boxed forms, buttons and the tooltip get 3–4px corners.
- Nothing exceeds 4px. Pills and fully rounded chips are not used.
- **Grains.** Each grain is an irregular 7- to 9-sided polygon seeded from the claim id. A claim keeps the same shape on every page, and its shape morphs between pages through a view transition.

## Motion & Micro-interaction

- **The one motion.** On the first visit in a session at 961px or wider, grains fall from the lid to their measured positions (Motion `animate`, stiffness 120, damping 13, staggered 8ms). The stack shakes once sideways, like a sieve shaker. The page is complete before it starts.
- Cross-document view transitions (280ms) carry the header between pages and morph a clicked grain into the case page's grain. Browsers without them simply navigate.
- Hover changes stroke weight or underline thickness. Tooltips fade in over 120ms.
- `prefers-reduced-motion` disables the drop, shake, tooltip fade and page transitions.
- No fade-and-slide-up entrances, scroll-triggered reveals, parallax or cursor effects.

## Voice & Content Strategy

- Write like a lab report: short declaratives, exact numbers, units, sources.
- State findings ("16 claimed bugs in the stack. None sent upstream.") and not slogans.
- Prose follows the same rules as the maintainer reports. Do not use:
  - "I" or "we" in reports
  - hype words such as critical, robust, seamless or comprehensive
  - em-dash asides
  - "not just X but Y"
  - triplets for rhythm
- Every number on the site is computed from the repository at build time or quoted with its source. If a value is missing, the page says so ("No record yet.") and never shows a placeholder.
- Rejected claims are shown with the reason. That is the product, not an embarrassment.

## Components

- **Sieve frame** (`@src/components/SieveStack.astro`). It has three columns: label, frame and tally.
  - Frame walls use brass with 45° ink hatching. They narrow from 16px to 9px at 760px.
  - The bed is paper with the woven-wire pattern along its floor. The pattern's pitch and wire radius shrink from G0 to G9.
- **Grain** (`@src/components/Grain.astro`). An SVG polygon filled by state. Its tooltip opens on hover and keyboard focus. At 960px and below it spans the sieve row to stay within the page.
- **Gate strip** (`@src/components/GateStrip.astro`). Ten cells in the grain fills. The resting gate gets a 2px outline. At 54rem and below the full gate names remain available to screen readers while the codes stay visible.
- **Boxed form.** A 2px ink frame with 1px ink rules between fields. Field labels are 14px muted text in sentence case.
- **Value pair.** "The library returns" next to "The claim says it should return". The expected value sits on brass pale.
- **Charts.** Observable Plot is rendered to static SVG at build time. Each chart has one log or linear scale, direct labels and a finding as its heading. The study chart aligns percentages in a separate column above a 620px container width. At narrower widths the percentages sit with the study names below each row. Keep the fixed and sent counts distinct on the log scale.
- **Code.** Shiki runs at build time with two custom themes, switched by `light-dark()`.

## Do's and Don'ts

- Do draw the real object (sieves, grains, test sheets) with real data in it. Don't add decorative shapes, blobs, background grids or illustrations that carry no information.
- Do use the four state fills consistently everywhere. Don't encode state with hue alone.
- Do keep mono for code. Don't use mono for labels, small data captions or figures.
- Don't use tracked all-caps eyebrows, `A · B · C` meta strings, `01 / 02 / 03` markers, arrows appended to links, a coloured or italic word in a headline, or "big number + small label" stat tiles.
- Don't use cream or beige grounds, serif display faces, purple or blue gradients, glassmorphism, glow shadows, or radius above 4px.
- Don't use Inter, Geist, Space Grotesk, Instrument Serif, Fraunces, Syne, Sora, Bricolage Grotesque or IBM Plex. These are documented defaults of generated sites.
- Don't add a sign-up block, testimonials or a closing call-to-action band. The site's footer states what it is and links the repository.
- Do pin every library to an exact version that has been public for at least two weeks.
- Do run the slop detectors and accessibility checks in `qa/` before calling a change done. If a rule here fails a detector, fix the page or record why the rule stands.
