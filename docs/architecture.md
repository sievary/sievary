# Architecture

Draft v0, 2026-12-05. How Sievary fits together. Rules are in `process-standard.md`; agent details in `agents.md`; contributor steps in `contributing.md`.

## One paragraph

People (and their agents) **hunt** for bugs in scientific libraries and submit **candidates**: a claim, a runnable reproducer, and ideally a patch. Sievary's **pipeline** runs ten gates over each candidate. Script gates re-run the reproducer and the patch in clean environments; agent gates (two model families, working blind where it matters) check the reference value, the documented contract, prior reports, severity, and the report. Every gate writes an append-only, hashed **evidence record**. The **owner** reviews the candidates that pass all technical checks and decides which to forward upstream personally, in their own words. The **site** renders all of it, including rejections and calibration results, from the repository.

## Who contributes what

| Contribution | Who | How it is trusted |
|---|---|---|
| Hunting (finding candidates) | anyone, with any tools | not trusted at all: the claim has to survive every gate |
| Patches | anyone | G6 re-runs the test before and after the fix; scope review |
| Human review lanes (for example a statistician checking a G3 contract question) | anyone not involved in the candidate | recorded as extra `human` lanes with their reasoning; the owner weighs them at G9 |
| Running gates | Sievary's runner tonight; later, volunteers' runners too | script gates: anyone can re-run and must get the same result; agent gates: packets and outputs are hashed and G2 code can be re-run |
| Approval and forwarding | the owner | personal, never automated |

Open question for the owner: should volunteers be able to run official agent lanes with their own model subscriptions? Proposal: yes for extra lanes, but each gate's deciding lanes run on Sievary-controlled runners until there is a reputation record.

## Data model

```
targets/projects.json                 which projects are in scope, their AI policy and contact status
candidates/SV-NNNN-slug/
  candidate.yaml                      the claim (submitter's words; never edited by the pipeline)
  reproduce.py                        public-API reproducer ending in SIEVARY_RESULT {...}
  patch/fix.patch, patch/test.patch   optional at intake, required at G6
  evidence/G<n>-<attempt>[-<lane>].json   append-only, hashed records
  report.md                           G7 output; what a maintainer would read
  forwarded.json                      only after the owner posts upstream
calibration/                          known-outcome cases and their sources
```

Status is never stored; it is derived from the latest evidence records (rules in `process-standard.md`).

## Components

| Component | Path | Role |
|---|---|---|
| CLI (`sievary`) | `pipeline/sievary/` | validate candidates, run G0/G1, verify evidence hashes, show status |
| Agent runner | `pipeline/agents/` | build blind packets, run Claude/Codex in a sandbox, record G2–G8 |
| Site generator | `site/` | static HTML from the repository; no server, no database |
| Contributor kit | `docs/contributing.md`, `targets/`, `.github/` templates | how to hunt and review |

## Trust model in brief

- **Re-runnable beats reputable.** Script evidence is accepted only if a fresh run in a clean environment reproduces it. Agent evidence records the exact packet hash, model and command.
- **Independence by construction.** Blind packets, hidden claim stores (bwrap), no web for blind lanes, different model families for paired lanes.
- **No self-review.** A contributor's agents cannot run gates on that contributor's candidates.
- **Calibration in public.** The pipeline's hit rate on known-true and known-false cases is shown per gate.
- **One human gate.** Only the owner approves and forwards reports. Automated gates cannot write a G9 record.

## Hosting

- [GitHub source](https://github.com/sievary/sievary)
- [Review site on GitHub Pages](https://sievary.github.io/sievary/)
- [Correctness intake](https://github.com/sievary/sievary/issues/new?template=candidate.yml). The workflow example is disabled. Run untrusted submissions only inside an isolated review environment.
