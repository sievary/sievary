# Maintainer report template (G7)

Draft v0. The report is what a maintainer reads. It must be understandable in two minutes by someone who has never heard of Sievary. **Budget: 250 words of prose**, not counting code blocks, output, or the patch. Shorter is better.

When the owner forwards it, they write the first paragraph (the Summary) in their own words and post it themselves (L6, L7).

---

````markdown
### <API>: <wrong result in plain words>

<!-- Summary: 1–2 sentences. What goes wrong, for what input. The owner rewrites this in their own words before posting. -->

**Reproducer** (<package> <version or commit>, Python <x.y>)

```python
<at most 20 lines, public API only, prints the actual and the expected value>
```

Output:
```
<actual output>
```

**Expected:** <value>. <One sentence on how it was derived: closed form, exact arithmetic, or an independent implementation.>

**Why this is a bug:** <One or two sentences quoting the documentation it contradicts, with a link.>

**Impact:** <Severity band in words, e.g. "silent wrong result on realistic input">. <One sentence on who hits it.>

**Cause:** <1–3 sentences pointing at the line(s) at the commit, with a permalink.>

**Fix:** <One sentence.> Patch and regression test below / in the linked PR. Name the revision used for the failing and passing test and the neighboring test module. Give the checked main revision when the patch pair was verified to apply there.

<details><summary>Patch</summary>

```diff
<fix + test diff>
```
</details>

**Related:** <links to related issues or PRs, or "none found" with the date searched>

<sub>Found with <tools/models>. Reproducer, reference values and patch were checked independently by <n> reviewers, including <the owner>, before posting.</sub>
````

---

## Lint rules (enforced at G7)

| Rule | Check |
|---|---|
| `budget` | prose ≤ 250 words (code, output, diff, and the disclosure line excluded) |
| `sections` | Reproducer, Expected, Why this is a bug, Impact, Cause, Fix, Related, disclosure all present, in this order |
| `reproducer_lines` | ≤ 20 non-empty lines |
| `no_hype` | none of: `critical` (unless S1), `severe`, `serious`, `major`, `alarming`, `dangerous`, `catastrophic`, `significant flaw`, `I believe`, `clearly`, `obviously`, `simply`, `just`, `robust`, `comprehensive`, `delve` |
| `no_first_person_ai` | no "I" or "we" in agent-written text; the owner adds their own voice in the Summary |
| `numbers_match` | every number in the report appears in an evidence record |
| `links` | every link resolves and points at the pinned commit or a stable doc version |
| `one_bug` | one API, one mechanism; no "while we were here" findings |
| `disclosure` | the final line states tools and human review |
