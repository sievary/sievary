# The Sievary standard

Draft v0, 2026-12-05. This is the contract between contributors, the pipeline, and maintainers. The schemas in `schema/` enforce its machine-checkable parts.

## Principles

1. **Maintainer time is the scarce resource.** Every rule below exists to spend less of it. When in doubt, do not forward.
2. **Checkable, not persuasive.** A gate passes on evidence that can be re-run, not on how convincing a write-up sounds.
3. **Independent eyes.** No gate is passed by the agent or person who made the claim. Agent reviewers work blind to the claim's reasoning where possible, and to each other.
4. **Small and complete.** One bug, one minimal patch, one short report. No refactors, no bonus fixes, no essays.
5. **Everything is public in the end, including failures.** Rejected candidates and the gate that stopped them are shown on the site. (Lesson L11 in `docs/research/prior-art.md`.)

## Candidate lifecycle

```
intake ─► G0 ─► G1 ─┬─► G2 (blind reference, 2 lanes) ─┐
                     ├─► G3 (contract + refuter)       ├─► G5 ─► G6 ─► G7 ─► G8 ─► G9 ─► forward (by the owner)
                     └─► G4 (prior art)                ┘
```

G2, G3 and G4 run in parallel and must not see each other's output. A candidate's status is derived from its evidence records:

| Status | Rule |
|---|---|
| `intake` | no evidence yet |
| `in_review` | latest attempt of every gate so far passed; next gate not yet run |
| `needs_work` | latest attempt of some gate is `inconclusive` |
| `rejected` | latest attempt of some gate is `fail` (the site names the gate) |
| `sieved` | G0–G8 latest attempts pass and G9 decision is `approve` |
| `forwarded` | the owner filed it upstream (recorded in `forwarded.json`) |
| `resolved` | upstream outcome recorded: `fixed`, `wontfix`, `duplicate`, `not_a_bug` |

A later attempt supersedes an earlier one only for the same gate and lane. Old attempts stay on disk and on the site.

## The reproducer protocol

`reproduce.py` (or `reproduce.R`) uses only the target's public API on supported input. It computes the library's output and an independent reference, then prints **as its last line**:

```
SIEVARY_RESULT {"bug_present": true, "observed": "...", "expected": "...", "detail": "short"}
```

`bug_present` is true when the library's output differs from the reference beyond the stated tolerance. It exits 0 whether or not the bug is present; a non-zero exit means the reproducer itself broke. The reference must not call the code under test.

## Gates

Each gate writes `evidence/<gate>-<attempt>[-<lane>].json` (schema `sievary.evidence/v0`). The `result` keys listed are required.

### G0 Intake (script)
Checks: `candidate.yaml` validates; id and directory match; target is listed in `targets/` and not opted out; API is public; at least one contract citation; reproducer file exists; `security: false`.
`result`: `{"checks": {name: bool}}`. Fail on any false. `security: true` stops the pipeline and routes to the project's private disclosure policy; nothing about it is published.

### G1 Reproduce (script, clean environment)
Runs the reproducer twice: against a build of the **pinned commit** and against **current main**.
`result`: `{"pinned": {"commit", "bug_present", "observed", "expected", "stdout_sha256"}, "main": {...same...}}`.
- `pass`: bug present at pinned **and** at main.
- `fail`: bug absent at pinned (not reproduced) **or** absent at main (already fixed; record as `already_fixed`, which also feeds G4).
- `inconclusive`: the environment could not be built; or the installed package's provenance cannot be tied to the commit (record what is known: wheel version, build date).

### G2 Blind reference (agents, 2 lanes from different model families)
Each lane receives a packet with: the API, its documentation, the exact input, and the reproducer's library call. It does **not** receive the claimed expected value, the derivation, or the other lane. It must derive the correct output independently (exact arithmetic, closed form, independent implementation) and show its work as runnable code.
`result`: `{"derived_expected", "method", "code_path", "agrees_with_claim", "agrees_with_library"}`.
- `pass` per lane: derived value agrees with the claim within tolerance and disagrees with the library. The runner compares, not the agent, using `pipeline/agents/reference_values.py` under the candidate's `tolerance`: `exact`, `correctly rounded binary64`, `missing versus finite`, or `rtol`/`atol`. A derived or claimed value that is not a literal cannot be compared and leaves the lane inconclusive. An observation that is no value at all, such as a crash, cannot match a derived value, so the runner records `agrees_with_library: false` and says why; G1 has already shown that the library differs from the claim.
- Gate passes only if both lanes pass. If lanes disagree, an adjudication lane (third agent, sees both lanes' code but not the claim) decides, and its record is kept.

### G3 Contract (agent + refuter)
Answers: is this a bug, or intended, documented, or out-of-scope behavior?
- Lane `a` checks the cited contract against the docs at the pinned commit and current docs: does the documentation promise the behavior the claim expects? Are the inputs supported?
- Lane `refuter` is instructed to argue the behavior is **not** a bug: intended design, documented limitation, floating-point tolerance the project accepts, inputs callers should validate, a deprecation path, or a known trade-off. It must give its single strongest argument with sources.
`result`: `{"contract_violated", "citations", "strongest_counterargument", "counterargument_defeated", "why"}`.
- `pass`: lane `a` finds the contract violated **and** the refuter's strongest argument is defeated by a citation, not by opinion.
- `fail`: documented or intended behavior. `inconclusive`: the docs are silent or ambiguous; the candidate may go to the owner as a documentation question, never as a bug.

### G4 Prior art (agent + tracker queries)
Searches the upstream tracker (issues and PRs, open and closed), release notes, the changelog on main, mailing lists or discussions, known external efforts (see `docs/research/prior-art.md`), and Sievary's own candidates.
`result`: `{"queries": [{"where", "query", "run_at", "hits"}], "matches": [{"url", "relation": "exact|same_mechanism|related", "fix_covers_claim": "yes|no|no_fix|unknown|not_applicable", "discusses_this_api", "note"}], "fixed_on_main"}`. Only matches in the upstream repository count.
- `fail`: exact duplicate, a same-mechanism report whose fix (merged or proposed) changes the code this reproducer runs, fixed on main, or a maintainer already decided the behavior is intended.
- `inconclusive` (owner decides): a same-mechanism report whose fix misses this reproducer (or that has no fix) but whose report or review discussion names this function, so maintainers may already know.
- Does not block: the same mistake reported or fixed only in other code. The evidence keeps the list; the report cites at most the three closest under Related.
- `pass`: no exact or same-mechanism match; related items are listed in the evidence, and the report cites the closest.

### G5 Worth it (agent, fixed rubric)
Scores the candidate with `docs/severity.md`. The question is "would a maintainer of this project want this report?", not "is it technically wrong?".
`result`: `{"severity": "S1|S2|S3|S4", "scores": {criterion: int}, "worth_reporting", "why"}`.
- `pass`: `worth_reporting` true and severity S1–S3. S4 (cosmetic, contrived input) fails by default.

### G6 Patch (script + agent review)
The script runs all four pytest phases with the pinned project's own configuration and records the file's SHA-256.
Applies `patch.test` alone to clean upstream source at the pinned commit that G1 authenticated, runs `test_selector`: must **fail**. Applies `patch.fix`, reruns: must **pass**. Runs `neighbor_selector`: no new failures compared with the unpatched pin. These are lane `script` (`pipeline/agents/g6.py`). G6 does not run the tests on current main. G1 has already shown the bug is still present on main, and G7 checks that both patch files apply cleanly to the main revision G1 checked; the report states both revisions.
`result`: `{"diff_stats": {"files", "added", "removed"}, "test_fails_before", "test_passes_after", "neighbor_tests": {"command", "baseline_failures", "patched_failures"}, "scope_ok", "scope_notes"}`.
Lane `review` is an agent that sees the claim, the two patch files and the unpatched source. It says, hunk by hunk, whether the claimed bug needs the change, lists unrelated changes, and tries the patched code on inputs beyond the claim's example to list any supported input where the same faulty operation is still wrong. A patch fails if it goes further than the bug, or if the same faulty operation stays wrong for ordinary inputs; unusual inputs it leaves wrong (float16 endpoints, say) are listed in the record. G6 passes only when both lanes pass.
It also checks the patch against the project's declared minimum Python and dependency versions; "unknown" leaves the gate unresolved.
`result` (review): `{"scope_ok", "hunks": [{"file", "summary", "needed", "why"}], "unrelated_changes": [], "left_unfixed": [], "minimal_alternative", "min_versions_ok": true|false|null, "min_versions_why"}`.
- Scope rules: touches only the code path of the bug; no renames, reformatting, refactors or unrelated fixes; keeps the public API; uses only features available at the project's minimum supported dependency versions. Default budget: **60 changed lines** in the fix and **40** in the test; going over needs a written reason that the owner accepts at G9.

### G7 Report (agent + lint)
Writes `report.md` from `docs/report-template.md`. The runner, not the writer, fills the report's diff block with the two patch files, byte for byte. Lint checks: word budget (**250 words** of prose, excluding code and the patch); required sections present; reproducer under 20 lines; no banned phrases (hype, "critical" unless S1, "I", claims of certainty about upstream intent); AI-use disclosure present; every number matches evidence.
`result`: `{"word_count", "lint": [{"rule", "ok", "detail"}], "report_sha256"}`. The ledger counts a pass only when `report_sha256` is the hash of the `report.md` the record read, every lint rule passed, and the word count is within budget.

### G8 Cold replay (agent from a different model family than G7)
A fresh agent gets **only** `report.md` and the patch files, in a clean environment. It must reproduce the bug, apply the patch, see the test pass, and judge whether the report alone is enough to understand the issue.
`result`: `{"reproduced", "patch_verified", "report_self_contained", "confusions": []}`. A pass needs all three true. The ledger also requires the record to depend on exactly one G7 record, passing and current, written by a different model provider than the replaying agent. A rewritten report therefore needs a new replay.

### G9 Owner sign-off (human)
The owner reads the report and the evidence summary, optionally assisted by their own review agent, and records a decision.
`result`: `{"checklist": {"understood_it": bool, "would_want_as_maintainer": bool, "patch_minimal": bool, "evidence_complete": bool, "ok_to_spend_maintainer_time": bool}, "decision": "approve|reject|revise", "note"}`.
Nothing is approved implicitly. The pipeline never writes a G9 record. The owner writes it by running `pipeline/owner_review/decide.py CANDIDATE --key KEY` in a terminal. The script rebuilds the review packet, asks the five questions and signs the record with `ssh-keygen -Y sign` (namespace `sievary-g9`). The ledger counts a decision only if all of these hold:
- the signature verifies against the owner's public key in `owner/allowed_signers` (principal `owner`);
- `depends_on` lists exactly the current G0–G8 records, in every lane;
- `inputs.files` covers the manifest, reproducer, patch and report, at hashes that still match.

Any later record or file change sends the candidate back to the owner. `approve` needs yes to all five questions; `reject` and `revise` need a note. The signing key must be one agents cannot use: a hardware key (`ssh-keygen -t ed25519-sk -O verify-required`) or a passphrase-protected key that is never added to `ssh-agent`. Until `owner/allowed_signers` exists, no candidate can pass G9. Changes to that file should come only from the owner.

## Forwarding rules

- The owner files the report upstream **personally**, writing the opening paragraph in their own words, with this disclosure: tools used, what was AI-generated, what a human checked. This follows NumPy, SciPy, SymPy and Linux policy (L7).
- At most **2 open Sievary reports per project** at a time (proposed; owner to confirm). The next one waits until one is resolved.
- Respect each project's AI policy and any opt-out in `targets/`.
- Record the upstream link and, later, the outcome in `forwarded.json`. Outcomes feed the public precision numbers.

## Calibration

The pipeline is measured on cases with known outcomes (`calibration/`): merged upstream fixes (real), and claims maintainers rejected as intended or duplicate (not real). Agents never see `calibration.known_outcome`. The site reports, per gate, how many known-false cases it stopped and how many known-true cases it wrongly stopped. A gate that passes every known-false case is broken.

## What counts as independent

| Gate | Minimum independence |
|---|---|
| G2 | two lanes, different model families (for example Claude and GPT), neither sees the claim's expected value or reasoning |
| G3 | lane `a` and `refuter` are separate runs; the refuter is told to argue against the claim |

Agent lanes run in a bubblewrap sandbox that mounts empty directories over every claim store, the run store of earlier packets, and the workers' caches. It binds back only the current packet and, read-only, the interpreter environment the packet names. Agent runs load none of the owner's agent setup: no user settings, hooks, MCP servers, plugins, memories or global instructions. Only G4 can reach the web (Codex web search and the GitHub app for issue, PR and commit search). Every other lane runs with web search, apps and web tools turned off, and `pipeline/tests/test_verdicts.py` checks the flags for each gate. Runs before 2026-12-05 03:50 CST hid the claim stores but not the run store, and they inherited the owner's agent setup. They were blind by protocol (the packet omits what a lane must not see). Their Codex logs show no reads outside the packet, no web search and no app calls outside G4.
| G4 | any agent, but queries and hit lists are recorded so a person can repeat them |
| G8 | different model family from the G7 writer; sees only what a maintainer would see |
| G9 | the owner |

A contributor's own agents may hunt and draft, but cannot run any gate on their own candidate.
