# Agent structure

Draft v0, 2026-12-05. How Sievary uses agents, what each one may see, and how independence is enforced. The process rules are in `docs/process-standard.md`; this document is the implementation plan for them (workstream W3).

## Two sides

**Contributor side (outside the pipeline).** Anyone's agents hunt for candidates in a target module and draft `candidate.yaml`, `reproduce.py` and, ideally, a patch. Sievary gives hunters a guide (`docs/contributing.md`) and a target list, but does not run or trust their agents. Hunting is cheap (about $10 per valid bug in Anthropic's study, L14); checking is the expensive part, and that is where Sievary spends effort.

**Pipeline side.** Agents that Sievary runs to check a candidate. They never act upstream, never edit `candidate.yaml`, and never run a gate on a candidate they or their operator submitted.

## Pipeline roles

| Role | Gate | Runs as | Sees | Must not see |
|---|---|---|---|---|
| Intake checker | G0 | script | candidate.yaml, targets/ | — |
| Reproducer | G1 | script in a clean env (pinned + main) | reproduce.py | — |
| Reference deriver, lane a | G2 | Codex (`codex exec`) | API name, its docs, the input, the library call | claimed expected value, derivation, summary, other lane, calibration outcome |
| Reference deriver, lane b | G2 | Claude (`claude -p`) | same packet as lane a | same as lane a |
| Adjudicator (only on disagreement) | G2 | the family not used by the disagreeing lane that erred, or a third model | both lanes' code and values | the claim |
| Contract reader | G3 | Claude or Codex | claim summary, observed and expected values, cited contract, docs at pinned and current versions | calibration outcome, submitter identity |
| Refuter | G3 | the other family | same as contract reader, plus an instruction to argue "not a bug" | the contract reader's output |
| Prior-art searcher | G4 | either, with web and `gh` read access | claim, API, mechanism | calibration outcome |
| Triage scorer | G5 | either | candidate, G1–G4 summaries, `docs/severity.md` | calibration outcome |
| Scope reviewer | G6 (lane `review`) | Claude | the claim (summary, observed, expected), `fix.patch`, `test.patch`, unpatched copies of the touched files | the claimant's reasoning, other lanes, the web |
| Report writer | G7 | either | candidate, evidence summaries, template | calibration outcome |
| Cold replayer | G8 | the family that did **not** write the report | report.md and patch files only | everything else |
| Owner's review assistant | G9 | chosen by the owner | everything | — (the owner decides) |

## How "must not see" is enforced

1. **Packets, not repositories.** The runner builds a packet directory per agent run containing only the allowed files (`packet.json`, docs excerpts, a stub script that calls the library). Its sha256 goes into the evidence record.
2. **Filesystem hiding.** Agent CLIs run under `bwrap` with the Sievary checkout, the scientific-correctness registry, the audit runs and other candidate stores replaced by empty tmpfs mounts. The agent can still use the Python environments to compute.
3. **No web for blind lanes.** G2 and G8 lanes run with web tools disabled (`--disallowedTools WebSearch,WebFetch` for Claude; no web search tool for Codex), because many registry findings and calibration outcomes are public.
4. **Structured output.** Every agent must return JSON matching a per-gate output schema (`claude --json-schema`, `codex exec --output-schema`). The runner validates it, wraps it into an evidence record, and rejects free-form answers.
5. **Fresh sessions.** Each run is a new, ephemeral session (`codex exec --ephemeral`, `claude -p --no-session-persistence` where supported). No memory carries over between candidates.

Residual risk: an agent could recognize a famous bug from training data. Calibration cases are chosen to include recent (2026) outcomes to limit this, and G2 asks for runnable derivation code, which is checked by re-running it.

## Model assignment (overnight defaults)

- Codex lanes: the local Codex default model, reasoning effort `high`.
- Claude lanes: `claude-sonnet-5-5` to keep the lead session's usage budget intact; switch to Opus for adjudication.
- Never let one family run every agent gate on a candidate: G2 uses both; G3's refuter is the other family from its contract reader; G8 is the other family from G7.

## Runner interface

```
python -m pipeline.agents.run_gate <candidate_dir> <G2|G3|G4|G5|G6|G7|G8> --lane <a|b|refuter|review|adjudication> --agent <codex|claude> [--dry-run]
```

It writes the packet to `runs/<candidate>/<gate>-<lane>-<timestamp>/` (not committed), runs the agent in the sandbox, validates output, and writes `evidence/<gate>-<attempt>-<lane>.json`. `--dry-run` builds and prints the packet without calling a model, so packets can be reviewed for leaks.

Prompts live in `pipeline/agents/prompts/<gate>-<lane>.md`. Output schemas live in `pipeline/agents/schemas/<gate>.json`.

## Failure handling

- Agent error, timeout or invalid JSON: record `inconclusive` with the error, never `pass`.
- Lane disagreement at G2 or G3: adjudication lane; both original records stay.
- Any agent claiming certainty without a runnable check (G2) is `inconclusive`.
- Rate and cost guard: at most 2 concurrent agent runs; each run has a time limit (G2: 15 min, others: 10 min).
